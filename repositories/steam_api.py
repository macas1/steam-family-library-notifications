
from requests import Response, get as get_request

class SteamApi:
    _GET_OWNED_GAMES = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/"
    _GET_APP_DETAILS = "https://store.steampowered.com/api/appdetails"
    _GET_USERS = "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002"
    _REQUEST_TIMEOUT = 60
    _requests_cache = {}

    @staticmethod
    def _cached_get(url: str, params: dict | None = None, **kwargs) -> Response:
        params = params or {}
        key = (url, frozenset(params.items()))

        if key in SteamApi._requests_cache:
            return SteamApi._requests_cache[key]

        response = get_request(url, params=params, **kwargs)
        SteamApi._requests_cache[key] = response
        return response

    @staticmethod
    def get_user_owned_games(api_keys: list[str], user_id: int) -> dict:
        """ Will make a call with each api_key and only return common apps that were found """
        results = []

        for api_key in api_keys:
            # Make api call
            params = {
                "key": api_key,
                "steamid": user_id,
                "include_appinfo": "true",
                "skip_unvetted_apps": "false",
                "format": "json"
            }
            response = SteamApi._cached_get(
                SteamApi._GET_OWNED_GAMES,
                params=params,
                timeout=SteamApi._REQUEST_TIMEOUT
            )

            # Validate Response
            response.raise_for_status()
            response_data = response.json().get("response")
            if response_data is None:
                raise RuntimeError("Steam GetOwnedGames response is missing 'response'")

            # Store result
            games = {
                game["appid"]: {
                    "playtime": game.get("playtime_forever", 0),
                    "time_last_played": game.get("rtime_last_played", 0),
                    "icon_hash": game.get("img_icon_url"),
                }
                for game in response_data.get("games", []) or []
            }
            results.append(games)

        if not results:
            return {}

        # Get app ids shared by all API key results
        common_app_ids = set(results[0].keys())

        for games in results[1:]:
            common_app_ids &= set(games.keys())
        
        # Return as dict
        return {
            app_id: results[0][app_id]
            for app_id in common_app_ids
        }
    
    @staticmethod
    def get_app_details_web(app_id: int):
        params = {
            "appids": app_id,
        }
        response = SteamApi._cached_get(SteamApi._GET_APP_DETAILS, params=params, timeout=SteamApi._REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()
        return data[str(app_id)]["data"]
    
    @staticmethod
    def get_user_info(api_key: str, user_ids: list[int]) -> list[dict]:
        params = {
            "key": api_key,
            "steamids": ",".join(map(str, user_ids)),
        }
        response = SteamApi._cached_get(SteamApi._GET_USERS, params=params, timeout=SteamApi._REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()

        # Convert to map
        user_info_map = {}
        for user in data["response"]["players"]:
            user_info_map[user["steamid"]] = user
        return user_info_map      