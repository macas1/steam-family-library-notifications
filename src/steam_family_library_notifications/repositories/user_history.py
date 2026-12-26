import csv, os
from datetime import date
from structs import SteamUserData
from project import USER_DATA_DIR

class UserHistory:
    CSV_HEADER_ID = "app_id"
    CSV_HEADER_DATE_FIRST_SEEN = "date_first_seen"
    CSV_HEADER_DATE_LAST_SEEN = "date_last_seen"
    CSV_HEADER_DATE_LAST_REMOVED = "date_last_removed"

    @staticmethod
    def read_from_file(user_id) -> list[dict]:
        """ Gets recorded data from last time the users apps were observed and stores as List[Dict]"""
        file_path = os.path.join(USER_DATA_DIR, f"{user_id}.csv")
        games_data = []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != [
                    UserHistory.CSV_HEADER_ID, 
                    UserHistory.CSV_HEADER_DATE_FIRST_SEEN, 
                    UserHistory.CSV_HEADER_DATE_LAST_SEEN, 
                    UserHistory.CSV_HEADER_DATE_LAST_REMOVED
                ]:
                    raise KeyError("Invalid CSV column layout")
                for row in reader:
                    games_data.append({
                        UserHistory.CSV_HEADER_ID: int(row[UserHistory.CSV_HEADER_ID]),
                        UserHistory.CSV_HEADER_DATE_FIRST_SEEN: row[UserHistory.CSV_HEADER_DATE_FIRST_SEEN],
                        UserHistory.CSV_HEADER_DATE_LAST_SEEN: row[UserHistory.CSV_HEADER_DATE_LAST_SEEN],
                        UserHistory.CSV_HEADER_DATE_LAST_REMOVED: row[UserHistory.CSV_HEADER_DATE_LAST_REMOVED]
                    })
        except FileNotFoundError:
            print(f"Info: File does not exist for user {user_id}")
        except (KeyError, ValueError, csv.Error):
            print(f"Info: File for user {user_id} is corrupted or in an invalid format")
        return games_data

    @staticmethod
    def get_updated_record(user_data: list[dict], new_ids: set, removed_ids: set) -> list[dict]: #TODO: just update data? It's a different structure
        """ Writes user game data to record what has been observed. Returns new observation data. """
        today = date.today().isoformat()

        # Copy old data
        rows = {row[UserHistory.CSV_HEADER_ID]: row.copy() for row in user_data}

        # Update rows
        for appid, row in rows.items():
            if appid in removed_ids:
                row[UserHistory.CSV_HEADER_DATE_LAST_REMOVED] = today
            elif appid in new_ids:
                row[UserHistory.CSV_HEADER_DATE_LAST_REMOVED] = ""
                row[UserHistory.CSV_HEADER_DATE_LAST_SEEN] = today
            else:
                row[UserHistory.CSV_HEADER_DATE_LAST_SEEN] = today
        
        # Add new rows
        for appid in new_ids:
            if appid not in rows:
                rows[appid] = {
                    UserHistory.CSV_HEADER_ID: appid,
                    UserHistory.CSV_HEADER_DATE_FIRST_SEEN: today,
                    UserHistory.CSV_HEADER_DATE_LAST_SEEN: today,
                    UserHistory.CSV_HEADER_DATE_LAST_REMOVED: ""
                }

        return rows
    
    @staticmethod
    def get_ids(user_data):
        return {row[UserHistory.CSV_HEADER_ID] for row in user_data if not row[UserHistory.CSV_HEADER_DATE_LAST_REMOVED]}
    
    @staticmethod
    def write_steam_user_data_to_file(user_data: SteamUserData) -> None:
        for user in user_data.steam_users:
            file_path = os.path.join(
                USER_DATA_DIR,
                f"{user.steam_id}.csv"
            )

            with open(file_path, "w", newline="", encoding="utf-8") as f:
                # Create write and write headers
                writer = csv.DictWriter(
                    f,
                    fieldnames=[
                        UserHistory.CSV_HEADER_ID,
                        UserHistory.CSV_HEADER_DATE_FIRST_SEEN,
                        UserHistory.CSV_HEADER_DATE_LAST_SEEN,
                        UserHistory.CSV_HEADER_DATE_LAST_REMOVED
                    ]
                )
                writer.writeheader()

                # Reconstruct csv rows for this user and write them
                for appid, app_data in user.game_data.apps.items():
                    writer.writerow({
                        UserHistory.CSV_HEADER_ID: appid,
                        UserHistory.CSV_HEADER_DATE_FIRST_SEEN: app_data.date_first_seen,
                        UserHistory.CSV_HEADER_DATE_LAST_SEEN: app_data.date_last_seen,
                        UserHistory.CSV_HEADER_DATE_LAST_REMOVED: app_data.date_last_removed
                    })