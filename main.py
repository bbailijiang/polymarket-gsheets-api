from initial_config import SPREADSHEET_ID, GOOGLE_CREDENTIALS_FILE, POLYMARKET_EVENTS, LEAGUE_TABS
import polymarket_config
import gsheets_config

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

            worksheet = gsheets_config.connect_to_sheet(worksheet_name)
            gsheets_config.setup_header(worksheet)
            recent_events = gsheets_config.get_recent_events(worksheet)
            
            # Get the events for this league
            events = polymarket_config.get_open_events_from_url(url)

            all_rows = []

            for event in events:
                event_title = event.get("title", "Unknown event")

                if event_title.strip().lower() in recent_events:
                    print(f"Already imported: {event_title}")
                    continue

                print(f"New game found: {event_title}") # only if it didn't already exist

                rows = polymarket_config.get_polymarket_data(event)
                all_rows.extend(rows)

            gsheets_config.write_to_sheet(all_rows, worksheet_name)

        except Exception as error:
            print(f"ERROR: {error}")

    if all_rows == []:
        print("No data to write.")


if __name__ == "__main__":
    main()