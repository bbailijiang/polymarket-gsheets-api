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

def get_recent_events(worksheet, x=60):
    """
    Get the last x games of the tab.
    Returns list of STRINGS.
    Used to avoid IMPORTING the same game if we already have.
    """
    first_col = worksheet.col_values(1)

    existing_events = first_col[4:]

    last_events = existing_events[-x:]

    return {
        event.strip().lower()
        for event in last_events
        if event.strip()
    }

def get_recent_rows(worksheet, x=60):
    """
    Same as get_recent_events, but for actual rows
    Returns ROWS
    Used for checking and UPDATING results
    """
    all_rows = worksheet.get_all_values()

    data_rows = all_rows[4:]

    return data_rows[-x:]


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

def update_match_result(worksheet, match_name, result, x=60):
    """
    Find a match in the last 30 rows and update outcome if column B is empty.
    """
    all_data_values = worksheet.get_all_values()[1:]
    start_index = max(0, len(all_data_values) - x)

    for i in range(start_index, len(all_data_values)):
        row = all_data_values[i]

        if not row:
            continue

        match = row[0].strip().lower()

        # if the names match
        if match == match_name.strip().lower():
            existing_result = row[1].strip() if len(row) > 1 else ""

            # if col B already has something in it
            if existing_result:
                print(f"Result already entered: {match_name}")
                return False

            # else
            sheet_row = i + 2
            worksheet.update(range_name=f"B{sheet_row}", values=[[result]])

            print(f"Updated result: {match_name} -> {result}")
            return True
        
    print(f"Couldn't find match in spreadsheet: {match_name}")
    return False

