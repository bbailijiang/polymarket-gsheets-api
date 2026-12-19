import json
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
import gspread


# ============================================================
# CONFIGURATION
# ============================================================

# Paste your Google Sheet ID here.
SPREADSHEET_ID = "1XPU1S78jp7WRdtaZPGpAHjaj0iniJivzzqgT6lpzEds"

# Name of the tab inside your Google Sheet.
WORKSHEET_NAME = "Polymarket"

# Put one or more Polymarket event URLs here.
POLYMARKET_EVENTS = [
    "https://polymarket.com/sports/soccer/sidebar/leagues/epl/games"
]

# Location of your Google service-account credentials.
GOOGLE_CREDENTIALS_FILE = "service_account.json"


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
    """
    Retrieve event information from Polymarket's Gamma API.
    """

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
    """
    Get the current BUY price for an outcome token.

    Polymarket returns prices as numbers between 0 and 1.

    Example:
        0.36 means $0.36 per share.
    """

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

    event_url = (
        f"https://polymarket.com/event/{event.get('slug')}"
    )

    rows = []

    for market in event.get("markets", []):

        # Only keep home win, draw, away win market.
        # Can expand to different markets if desired (for future, but unlikely)
        if market.get("sportsMarketType") != "moneyline":
            continue

        # Skip closed markets.
        if market.get("closed") is True:
            continue

        outcomes = parse_json_field(
            market.get("outcomes", [])
        )

        token_ids = parse_json_field(
            market.get("clobTokenIds", [])
        )

        for outcome, token_id in zip(outcomes, token_ids):

            try:
                price = get_buy_price(token_id)
            except requests.RequestException as error:
                print(
                    f"Could not get price for {outcome}: {error}"
                )
                price = None

            rows.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event_title,
                "market": market.get("question", ""),
                "outcome": outcome,
                "price": price,
                "probability": (
                    price * 100
                    if price is not None
                    else None
                ),
                "url": event_url,
            })

    return rows


# ============================================================
# GOOGLE SHEETS
# ============================================================

def connect_to_sheet():
    """
    Connect to Google Sheets using our service account.
    """

    client = gspread.service_account(
        filename=GOOGLE_CREDENTIALS_FILE
    )

    spreadsheet = client.open_by_key(SPREADSHEET_ID)

    try:
        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(
            title=WORKSHEET_NAME,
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
            "Timestamp",
            "Event",
            "Market",
            "Team / Outcome",
            "Share Cost",
            "Implied Probability (%)",
            "Polymarket URL",
        ])


def write_to_sheet(rows):
    """
    Add all results to Google Sheets.
    """

    worksheet = connect_to_sheet()

    setup_header(worksheet)

    values = []

    for row in rows:
        values.append([
            row["timestamp"],
            row["event"],
            row["market"],
            row["outcome"],
            row["price"],
            row["probability"],
            row["url"],
        ])

    if values:
        worksheet.append_rows(
            values,
            value_input_option="USER_ENTERED",
        )

    print(f"Added {len(values)} rows to Google Sheets.")


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():

    all_rows = []

    for url in POLYMARKET_EVENTS:

        print(f"\nReading: {url}")

        try:

            # Get all events associated with this URL
            events = get_events_from_url(url)

            print(f"Found {len(events)} events.")

            # Process each event individually
            for event in events:

                print(f"Processing: {event.get('title')}")

                rows = get_polymarket_data(event)

                print(f"Found {len(rows)} outcomes.")

                all_rows.extend(rows)

        except Exception as error:

            print(f"ERROR: {error}")

    if all_rows:
        write_to_sheet(all_rows)

    else:
        print("No data to write.")


if __name__ == "__main__":
    main()