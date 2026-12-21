import json
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
import gspread

# ============================================================
# CONFIGURATION
# ============================================================

SPREADSHEET_ID = "1XPU1S78jp7WRdtaZPGpAHjaj0iniJivzzqgT6lpzEds"
GOOGLE_CREDENTIALS_FILE = "service_account.json"

# Put one or more Polymarket event URLs here.
POLYMARKET_EVENTS = [
    "https://polymarket.com/sports/soccer/sidebar/leagues/epl/games",
    "https://polymarket.com/sports/soccer/sidebar/leagues/lal/games"
    # add more urls later, like la liga, bundesliga, etc.
]

# all leagues/competitions and their corresponding country/GSheet tab
# add more later, including Champions League, Europa League, World Cup, etc.
LEAGUE_TABS = {
    "epl": "England",
    "lal": "Spain",
    "serie-a": "Italy",
    "bundesliga": "Germany"
}

# ============================================================
# POLYMARKET
# ============================================================

GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API = "https://clob.polymarket.com"


def get_slug(event_url):
    """
    Convert a Polymarket event URL into its event slug.

    Example:
        https://polymarket.com/event/example-event
    becomes:
        example-event
    """

    parsed = urlparse(event_url)
    parts = [part for part in parsed.path.split("/") if part]

    if "event" not in parts:
        raise ValueError(
            f"Could not find '/event/' in URL: {event_url}"
        )

    event_index = parts.index("event")

    if event_index + 1 >= len(parts):
        raise ValueError(
            f"Could not determine event slug from URL: {event_url}"
        )

    return parts[event_index + 1]


def get_event(event_url):
    slug = get_slug(event_url)

    response = requests.get(
        f"{GAMMA_API}/events",
        params={"slug": slug},
        timeout=20,
    )

    response.raise_for_status()

    events = response.json()

    if not events:
        raise ValueError(
            f"Polymarket returned no event for slug: {slug}"
        )

    return events[0]

def get_events_from_url(url):
    """
    Accept either:
    1. An individual Polymarket event URL
    2. A league URL

    Return a list of events.
    """

    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]

    # CASE 1: Individual event URL
    if "event" in parts:
        return [get_event(url)]

    # CASE 2: League URL
    if "leagues" in parts:

        # Extract league abbreviation (e.g. epl)
        league_index = parts.index("leagues")
        league_slug = parts[league_index + 1]

        # Get all sports/leagues from Polymarket
        response = requests.get(
            f"{GAMMA_API}/sports",
            timeout=20
        )

        response.raise_for_status()

        sports = response.json()

        print("Debug:")
        for item in sports:
            print(
            "Sport:", item.get("sport"),
            "| Name:", item.get("name"),
            "| Series:", item.get("series")
            )

        # Find the league matching our URL
        league = next(
            (
                sport for sport in sports
                if sport.get("sport", "").lower() == league_slug.lower()
            ),
            None
        )

        if league is None:
            raise ValueError(
                f"Could not find league: {league_slug}"
            )

        # Extract its series ID
        series_id = league.get("series")

        if not series_id:
            raise ValueError(
                f"No series ID found for {league_slug}"
            )

        print(f"Found league: {league_slug}")
        print(f"Series ID: {series_id}")

        # Retrieve all active events in this league
        response = requests.get(
            f"{GAMMA_API}/events",
            params={
                "series_id": series_id,
                "active": "true",
                "closed": "false",
                "limit": 500
            },
            timeout=20
        )

        response.raise_for_status()

        return response.json()

    raise ValueError("Unsupported Polymarket URL.")

def parse_json_field(value):
    """
    Some Polymarket fields are returned as JSON strings.

    For example:

        '["Scotland", "Slovenia", "Draw"]'

    needs to become:

        ["Scotland", "Slovenia", "Draw"]
    """

    if isinstance(value, str):
        return json.loads(value)

    return value


def get_buy_price(token_id):
    response = requests.get(
        f"{CLOB_API}/price",
        params={
            "token_id": token_id,
            "side": "BUY",
        },
        timeout=20,
    )

    response.raise_for_status()

    data = response.json()

    price = data.get("price")

    if price is None:
        return None

    return float(price)



def get_polymarket_data(event):

    event_title = event.get("title", "Unknown event")

    # Separate the home and away teams.
    teams = event_title.split(" vs. ")

    if len(teams) != 2:
        print(f"Could not identify teams in: {event_title}")
        return []

    home_team = teams[0].strip()
    away_team = teams[1].strip()

    home_price = None
    draw_price = None
    away_price = None

    for market in event.get("markets", []):

        # Only keep moneyline markets.
        # Could add more in the future, but unlikely right now
        if market.get("sportsMarketType") != "moneyline":
            continue

        # Skip closed markets.
        if market.get("closed") is True:
            continue

        question = market.get("question", "")

        outcomes = parse_json_field(
            market.get("outcomes", [])
        )

        token_ids = parse_json_field(
            market.get("clobTokenIds", [])
        )

        for outcome, token_id in zip(outcomes, token_ids):
            # Find the YES outcome only.
            if outcome.lower() != "yes":
                continue

            try:
                price = get_buy_price(token_id)
            except requests.RequestException as error:
                print(f"Could not get price: {error}")
                price = None

            # Determine which of the three outcomes this is.
            if "draw" in question.lower():
                draw_price = (price + 0.01) * 100
            elif home_team.lower() in question.lower():
                home_price = (price + 0.01) * 100
            elif away_team.lower() in question.lower():
                away_price = (price + 0.01) * 100

    if (home_price is None or draw_price is None or away_price is None):
        print(f"Skipping non-moneyline event: {event_title}")
        return []

    return [{
        "event": event_title,
        "manual_input": "",
        "home_price": home_price,
        "draw_price": draw_price,
        "away_price": away_price
    }]

# ============================================================
# GOOGLE SHEETS
# ============================================================

def connect_to_sheet(worksheet_name):
    """
    Connect to Google Sheets using our service account.
    """

    client = gspread.service_account(
        filename=GOOGLE_CREDENTIALS_FILE
    )

    spreadsheet = client.open_by_key(SPREADSHEET_ID)

    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(
            title=worksheet_name,
            rows=1000,
            cols=10,
        )

    return worksheet


def setup_header(worksheet):
    """
    Create column headings if the sheet is empty.
    """

    if not worksheet.get_all_values():
        worksheet.append_row([
            "Event",
            "",
            "Home win cost",
            "Draw cost",
            "Away win cost" 
        ])


def write_to_sheet(rows, worksheet_name):
    """
    Add all results to Google Sheets.
    """

    worksheet = connect_to_sheet(worksheet_name)

    setup_header(worksheet)

    values = []

    for row in rows:
        values.append([
            row["event"],
            row["manual_input"],
            row["home_price"],
            row["draw_price"],
            row["away_price"]
        ])

    if values:
        worksheet.append_rows(values,
            value_input_option="USER_ENTERED", table_range="A:E")

    print(f"Added {len(values)} rows to Google Sheets.")


# ============================================================
# MAIN PROGRAM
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
            events = get_events_from_url(url)

            all_rows = []

            for event in events:
                rows = get_polymarket_data(event)
                all_rows.extend(rows)

            write_to_sheet(all_rows, worksheet_name)

        except Exception as error:

            print(f"ERROR: {error}")

    if all_rows == []:
        print("No data to write.")


if __name__ == "__main__":
    main()