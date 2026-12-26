

from structs import SteamUserAppData, SteamAppData, SteamUserApps, SteamUserData, SteamUser
from repositories import SteamApi, UserHistoryManager, SteamPicsManager

class DataManager:
    """Static utility class for interacting with the Steam API."""    
    
    @staticmethod
    def get_user_owned_apps(api_keys: list[str], user_ids: list[int]) -> SteamUserData:
        """ Returns the users owned apps and any changes from the previous call as well as some game specific data returned by the same call """  
        game_data = {}
        user_data = []
        for user_id in user_ids:
            print(f"Info: Processing user {user_id}")

            # Get current games list
            current_games = DataManager._get_current_games(api_keys, user_id)
            
            # Get games list stored last run
            user_history = UserHistoryManager(user_id)
            user_history.read_from_file()

            # Get differences
            current_ids = {game_id for game_id in current_games}
            previous_ids = user_history.get_ids()

            added_ids = current_ids - previous_ids
            removed_ids = previous_ids - current_ids

            # Get new csv data from old data and current games
            new_app_data = user_history.get_updated_record(added_ids, removed_ids)
            
            # Group relevant data from above sources
            steam_user_apps = {}
            for appid, row in new_app_data.items():
                # User data
                steam_user_apps[appid] = SteamUserAppData(
                    date_first_seen=row[UserHistoryManager._CSV_HEADER_DATE_FIRST_SEEN], #TODO make getter
                    date_last_seen=row[UserHistoryManager._CSV_HEADER_DATE_LAST_SEEN], #TODO make getter
                    date_last_removed=row[UserHistoryManager._CSV_HEADER_DATE_LAST_REMOVED], #TODO make getter
                    playtime=current_games[appid]["playtime"] if appid in current_games else None,
                    time_last_played=current_games[appid]["time_last_played"] if appid in current_games else None
                )
                # App data
                if appid not in game_data:
                    game_data[appid] = SteamAppData(
                        icon_hash=current_games[appid]["icon_hash"] if appid in current_games else None
                    )

            # Store relevant user and user app data
            user_game_data = SteamUserApps(
                apps=steam_user_apps,
                added_app_ids=added_ids,
                removed_app_ids=removed_ids
            )
            user_data.append(
                SteamUser(
                    steam_id=user_id,
                    game_data=user_game_data
                )
            )

        return SteamUserData(
            steam_users=user_data,
            app_data=game_data
        )
    
    @staticmethod
    def _get_current_games(api_keys: list[str], user_id: int) -> dict:
        # Get games from api
        current_games = SteamApi.get_user_owned_games(api_keys, user_id)

        # Update pics_manager cache with details of each game
        SteamPicsManager.get_app_details(list(current_games))

        # Return games that are family sharable
        return {
            app_id: game_data
            for app_id, game_data in current_games.items()
            if DataManager._is_app_family_shared(app_id)
        }
    
    @staticmethod
    def _is_app_family_shared(app_id: int) -> bool:
        app_cli_data = SteamPicsManager.get_app_details([app_id])[app_id]
        return int(app_cli_data.get("common", {}).get("exfgls", 0)) == 0    
   