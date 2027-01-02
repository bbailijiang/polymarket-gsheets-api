import json
from urllib.parse import urlparse

import requests

GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API = "https://clob.polymarket.com"

def get_slug(event_url):
    """
    Example: https://polymarket.com/event/example-event
    becomes: example-event
    """

    parsed = urlparse(event_url)
    parts = [part for part in parsed.path.split("/") if part]

    if "event" not in parts:
        raise ValueError(f"Could not find '/event/' in URL: {event_url}")

    event_index = parts.index("event")

    if event_index + 1 >= len(parts):
        raise ValueError(
            f"Could not determine event slug from URL: {event_url}"
        )

    return parts[event_index + 1]

def get_parts(url):
    """
    Returns parts of the url separated by forward slashes (/)
    """
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]

    return parts

def get_series_id_from_url(url):
    """
    Find the Polymarket series ID corresponding to a league URL.
    """

    parts = get_parts(url)

    # Handling individual matches and other non-league events
    # given implementation, most likely won't be raised, but just in case
    if "leagues" not in parts:
        raise ValueError(f"Not a league URL: {url}")

    # League URL 
    league_index = parts.index("leagues")

    # safety access check here just in case
    if league_index + 1 >= len(parts):
        raise ValueError(f"Could not determine league from URL: {url}")

    league_slug = parts[league_index + 1]

    print(f"Found league index: {league_index}")
    print(f"Found league slug: {league_slug}")

    response = requests.get(
        f"{GAMMA_API}/sports",
        timeout=20
    )

    response.raise_for_status()

    sports = response.json()

    league = next((sport for sport in sports
            if sport.get("sport", "").lower() == league_slug.lower()),
        None)

    if league is None:
        raise ValueError(f"Could not find league: {league_slug}")

    return league.get("series")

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

def get_open_events_from_url(url):
    """
    Accept either an individual Polymarket event URL or a league URL.
    Return a list of OPEN events.
    """
    parts = get_parts(url)

    # Individual event url:
    if "event" in parts:
        return [get_event(url)]

    # League url:
    series_id = get_series_id_from_url(url)

    print(f"Series ID: {series_id}")

    # Retrieve all active events in this league
    open_response = requests.get(
        f"{GAMMA_API}/events",
        params={
            "series_id": series_id,
            "active": "true",
            "closed": "false",
             "limit": 500
        },
        timeout=20
    )

    open_response.raise_for_status()

    return open_response.json()

def get_closed_events_from_url(url):
    """
    Similar to above, but retrieve CLOSED/COMPLETED events from a url
    """
    parts = get_parts(url)

    # Individual event url:
    if "event" in parts:
        event = get_event(url)
        if event.get("closed") is True:
            return [event]
        return []
    
    # League url:
    series_id = get_series_id_from_url(url)

    closed_response = requests.get(
        f"{GAMMA_API}/events",
        params={
            "series_id": series_id,
            "active": "false",
            "closed": "true",
            "limit": 500
        },
        timeout=20
    )
    
    closed_response.raise_for_status()
    
    return closed_response.json()
    

def parse_json_field(value):
    """
    Make it not a JSON string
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
                # prices rounded up and multiplied by 100 to become cents
                draw_price = (price + 0.01) * 100
            elif home_team.lower() in question.lower():
                home_price = (price + 0.01) * 100
            elif away_team.lower() in question.lower():
                away_price = (price + 0.01) * 100

    if (home_price is None or draw_price is None or away_price is None):
        # print(f"Skipping non-moneyline event: {event_title}")
        return []

    return [{
        "event": event_title,
        "manual_input": "",
        "home_price": home_price,
        "draw_price": draw_price,
        "away_price": away_price
    }]

def get_match_result(event):
    """
    Given a closed match, determine the result.
    Return "Home", "Away", "Draw", or None if else.
    """

    event_title = event.get("title", "Unknown event")

    teams = event_title.split(" vs. ")

    # if for some reason something bad happens
    if len(teams) != 2:
        return None

    home_team = teams[0].strip()
    away_team = teams[1].strip()

    for market in event.get("markets", []):

        if market.get("sportsMarketType") != "moneyline":
            continue

        outcomes = parse_json_field(
            market.get("outcomes", [])
        )

        outcome_prices = parse_json_field(
            market.get("outcomePrices", [])
        )

        question = market.get("question", "").lower()

        # Find the resolved YES outcome.
        for outcome, outcome_price in zip(outcomes, outcome_prices):

            if outcome.lower() != "yes":
                continue

            # A resolved YES outcome should have a price of 1.
            if float(outcome_price) != 1.0:
                continue

            if "draw" in question:
                return "Draw"

            elif home_team.lower() in question:
                return "Home"

            elif away_team.lower() in question:
                return "Away"

    return None
