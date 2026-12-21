import json
from urllib.parse import urlparse

import requests
import gspread

from initial_config import SPREADSHEET_ID, GOOGLE_CREDENTIALS_FILE, POLYMARKET_EVENTS, LEAGUE_TABS
import polymarket_config
import gsheets_config

# ============================================================
# MAIN
# ============================================================

def main():

    all_rows = []

    for url in POLYMARKET_EVENTS:

        print(f"\nReading: {url}")

        try:

            # Extract the league slug from the URL
            league_slug = url.rstrip("/").split("/")[-2]

            # Find the corresponding spreadsheet tab
            worksheet_name = LEAGUE_TABS.get(league_slug)

            if worksheet_name is None:
                print(f"No spreadsheet tab configured for {league_slug}")
                continue

            # Get the events for this league
            events = polymarket_config.get_events_from_url(url)

            all_rows = []

            for event in events:
                rows = polymarket_config.get_polymarket_data(event)
                all_rows.extend(rows)

            gsheets_config.write_to_sheet(all_rows, worksheet_name)

        except Exception as error:

            print(f"ERROR: {error}")

    if all_rows == []:
        print("No data to write.")


if __name__ == "__main__":
    main()