import asyncio
import threading

from collections.abc import Mapping
from typing import Any

import vdf
from pysteam import SteamClient


class SteamPicsManager:
    _LOGIN_TIMEOUT = 90
    _PICS_TIMEOUT = 120

    # Shared class-level state.
    _client = None
    _client_context = None
    _cache: dict[int, dict[str, Any]] = {}

    # Dedicated event loop for the asynchronous Steam client.
    _loop = None
    _loop_thread = None
    _loop_ready = threading.Event()

    # Prevent simultaneous operations on the same client.
    _lock = threading.RLock()

    # --------------------------------------------------
    # Public synchronous interface
    # --------------------------------------------------

    @staticmethod
    def get_app_details(
        app_ids: list[int]
    ) -> dict[int, dict[str, Any]]:
        """
        Retrieve app metadata through Steam PICS.

        Logs in automatically when uncached app IDs need retrieving.
        Returns only apps returned by PICS, keyed by app ID.
        """

        with SteamPicsManager._lock:
            return SteamPicsManager._run(
                SteamPicsManager._get_app_details(app_ids)
            )

    @staticmethod
    def cleanup():
        """Disconnect from Steam and stop the event loop."""

        with SteamPicsManager._lock:
            if SteamPicsManager._loop is None:
                return

            try:
                SteamPicsManager._run(
                    SteamPicsManager._cleanup()
                )
            finally:
                SteamPicsManager._stop_event_loop()

    # --------------------------------------------------
    # Event loop management
    # --------------------------------------------------

    @staticmethod
    def _ensure_event_loop():
        if SteamPicsManager._loop is not None:
            return

        SteamPicsManager._loop = asyncio.new_event_loop()

        SteamPicsManager._loop_thread = threading.Thread(
            target=SteamPicsManager._run_event_loop,
            daemon=True
        )

        SteamPicsManager._loop_thread.start()
        SteamPicsManager._loop_ready.wait()

    @staticmethod
    def _run_event_loop():
        loop = SteamPicsManager._loop

        asyncio.set_event_loop(loop)
        SteamPicsManager._loop_ready.set()

        loop.run_forever()

        # Cancel any remaining tasks before closing.
        pending = asyncio.all_tasks(loop)

        for task in pending:
            task.cancel()

        if pending:
            loop.run_until_complete(
                asyncio.gather(*pending, return_exceptions=True)
            )

        loop.run_until_complete(
            loop.shutdown_asyncgens()
        )

        loop.close()

    @staticmethod
    def _run(coroutine):
        """Run an async operation and wait for its result."""

        SteamPicsManager._ensure_event_loop()

        if threading.current_thread() is SteamPicsManager._loop_thread:
            coroutine.close()
            raise RuntimeError(
                "Cannot call synchronous SteamPicsManager methods "
                "from its own event loop thread."
            )

        future = asyncio.run_coroutine_threadsafe(
            coroutine,
            SteamPicsManager._loop
        )

        return future.result()

    @staticmethod
    def _stop_event_loop():
        loop = SteamPicsManager._loop
        thread = SteamPicsManager._loop_thread

        SteamPicsManager._loop = None
        SteamPicsManager._loop_thread = None
        SteamPicsManager._loop_ready.clear()

        loop.call_soon_threadsafe(loop.stop)
        thread.join()

    # --------------------------------------------------
    # Asynchronous Steam operations
    # --------------------------------------------------

    @staticmethod
    async def _get_app_details(
        app_ids: list[int]
    ) -> dict[int, dict[str, Any]]:

        app_ids = list(dict.fromkeys(app_ids))

        # Get cached results.
        result = {
            app_id: SteamPicsManager._cache[app_id]
            for app_id in app_ids
            if app_id in SteamPicsManager._cache
        }

        # Identify missing apps.
        missing_ids = [
            app_id for app_id in app_ids
            if app_id not in SteamPicsManager._cache
        ]

        # Only connect when necessary.
        if missing_ids:
            await SteamPicsManager._login()

            response = await asyncio.wait_for(
                SteamPicsManager._client.get_product_info(
                    app_ids=missing_ids
                ),
                timeout=SteamPicsManager._PICS_TIMEOUT
            )

            apps = response.apps

            for app_id in missing_ids:
                app_info = apps.get(app_id)

                if app_info is None:
                    app_info = apps.get(str(app_id))

                if app_info is None:
                    continue

                app_info = SteamPicsManager._parse_app_info(app_info)

                SteamPicsManager._cache[app_id] = app_info
                result[app_id] = app_info

        # Preserve original request order.
        return {
            app_id: result[app_id]
            for app_id in app_ids
            if app_id in result
        }

    @staticmethod
    async def _login():
        """Connect to Steam if not already connected."""

        if SteamPicsManager._client is not None:
            return

        context = SteamClient()
        client = await context.__aenter__()

        try:
            await asyncio.wait_for(
                client.login_anonymous(),
                timeout=SteamPicsManager._LOGIN_TIMEOUT
            )

        except BaseException as error:
            await context.__aexit__(
                type(error),
                error,
                error.__traceback__
            )
            raise

        SteamPicsManager._client_context = context
        SteamPicsManager._client = client

    @staticmethod
    async def _cleanup():
        """Disconnect from Steam."""

        if SteamPicsManager._client_context is None:
            return

        context = SteamPicsManager._client_context

        SteamPicsManager._client = None
        SteamPicsManager._client_context = None

        await context.__aexit__(None, None, None)

    # --------------------------------------------------
    # Metadata parsing
    # --------------------------------------------------

    @staticmethod
    def _parse_app_info(app_info: Any) -> dict[str, Any]:
        if isinstance(app_info, bytes):
            app_info = app_info.decode("utf-8")

        if isinstance(app_info, str):
            app_info = app_info.rstrip("\x00")
            app_info = vdf.loads(app_info)

        if not isinstance(app_info, Mapping):
            raise TypeError(
                f"Unexpected PICS metadata type: {type(app_info).__name__}"
            )

        return dict(app_info.get("appinfo", app_info))