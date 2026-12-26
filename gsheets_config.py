import gspread

from initial_config import SPREADSHEET_ID, GOOGLE_CREDENTIALS_FILE, POLYMARKET_EVENTS, LEAGUE_TABS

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

def get_recent_events(worksheet, x=30):
    """
    Get the last x nonempty rows of the tab.
    Used to avoid importing the same game if we already have.
    """
    first_col = worksheet.col_values(1)

    existing_events = first_col[4:]

    last_events = existing_events[-x:]

    return {
        event.strip().lower()
        for event in last_events
        if event.strip()
    }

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
        # future: figure out if value has already been appended
        worksheet.append_rows(values,
            value_input_option="USER_ENTERED", table_range="A:E")

    print(f"Added {len(values)} rows to {worksheet_name}.")

