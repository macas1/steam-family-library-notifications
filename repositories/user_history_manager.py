import csv, os
from datetime import date
from structs import SteamUserData
from project import USER_DATA_DIR

class UserHistoryManager:
    _CSV_HEADER_ID = "app_id"
    _CSV_HEADER_DATE_FIRST_SEEN = "date_first_seen"
    _CSV_HEADER_DATE_LAST_SEEN = "date_last_seen"
    _CSV_HEADER_DATE_LAST_REMOVED = "date_last_removed"

    def __init__(self, user_id: int):
        self.user_id: int = user_id
        self.data: list[dict] | None = None

    def read_from_file(self) -> None:
        """ Gets recorded data from last time the users apps were observed and stores as List[Dict]"""
        file_path = os.path.join(USER_DATA_DIR, f"{self.user_id}.csv")
        games_data = []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != [
                    self._CSV_HEADER_ID, 
                    self._CSV_HEADER_DATE_FIRST_SEEN, 
                    self._CSV_HEADER_DATE_LAST_SEEN, 
                    self._CSV_HEADER_DATE_LAST_REMOVED
                ]:
                    raise KeyError("Invalid CSV column layout")
                for row in reader:
                    games_data.append({
                        self._CSV_HEADER_ID: int(row[self._CSV_HEADER_ID]),
                        self._CSV_HEADER_DATE_FIRST_SEEN: row[self._CSV_HEADER_DATE_FIRST_SEEN],
                        self._CSV_HEADER_DATE_LAST_SEEN: row[self._CSV_HEADER_DATE_LAST_SEEN],
                        self._CSV_HEADER_DATE_LAST_REMOVED: row[self._CSV_HEADER_DATE_LAST_REMOVED]
                    })
        except FileNotFoundError:
            print(f"Info: File does not exist for user {self.user_id}")
        except (KeyError, ValueError, csv.Error):
            print(f"Info: File for user {self.user_id} is corrupted or in an invalid format")
        self.data = games_data

    def get_updated_record(self, new_ids: set, removed_ids: set) -> list[dict]: #TODO: just update data? It's a different structure
        """ Writes user game data to record what has been observed. Returns new observation data. """
        today = date.today().isoformat()

        # Copy old data
        rows = {row[self._CSV_HEADER_ID]: row.copy() for row in self.data}

        # Update rows
        for appid, row in rows.items():
            if appid in removed_ids:
                row[self._CSV_HEADER_DATE_LAST_REMOVED] = today
            elif appid in new_ids:
                row[self._CSV_HEADER_DATE_LAST_REMOVED] = ""
                row[self._CSV_HEADER_DATE_LAST_SEEN] = today
            else:
                row[self._CSV_HEADER_DATE_LAST_SEEN] = today
        
        # Add new rows
        for appid in new_ids:
            if appid not in rows:
                rows[appid] = {
                    self._CSV_HEADER_ID: appid,
                    self._CSV_HEADER_DATE_FIRST_SEEN: today,
                    self._CSV_HEADER_DATE_LAST_SEEN: today,
                    self._CSV_HEADER_DATE_LAST_REMOVED: ""
                }

        return rows
    
    def get_ids(self):
        return {row[self._CSV_HEADER_ID] for row in self.data if not row[self._CSV_HEADER_DATE_LAST_REMOVED]}
    
    @staticmethod
    def write_steam_user_data_to_file(user_data: SteamUserData) -> None: # TODO: Make this single user and not static?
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
                        UserHistoryManager._CSV_HEADER_ID,
                        UserHistoryManager._CSV_HEADER_DATE_FIRST_SEEN,
                        UserHistoryManager._CSV_HEADER_DATE_LAST_SEEN,
                        UserHistoryManager._CSV_HEADER_DATE_LAST_REMOVED
                    ]
                )
                writer.writeheader()

                # Reconstruct csv rows for this user and write them
                for appid, app_data in user.game_data.apps.items():
                    writer.writerow({
                        UserHistoryManager._CSV_HEADER_ID: appid,
                        UserHistoryManager._CSV_HEADER_DATE_FIRST_SEEN: app_data.date_first_seen,
                        UserHistoryManager._CSV_HEADER_DATE_LAST_SEEN: app_data.date_last_seen,
                        UserHistoryManager._CSV_HEADER_DATE_LAST_REMOVED: app_data.date_last_removed
                    })