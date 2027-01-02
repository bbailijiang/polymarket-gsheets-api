SPREADSHEET_ID = "1XPU1S78jp7WRdtaZPGpAHjaj0iniJivzzqgT6lpzEds"
GOOGLE_CREDENTIALS_FILE = "service_account.json"

# Put one or more Polymarket event URLs here.
POLYMARKET_EVENTS = [
    "https://polymarket.com/sports/soccer/sidebar/leagues/epl/games"
    # "https://polymarket.com/sports/soccer/sidebar/leagues/bun/games", 
    # "https://polymarket.com/sports/soccer/sidebar/leagues/lal/games",
    # "https://polymarket.com/sports/soccer/sidebar/leagues/sea/games",
    # "https://polymarket.com/sports/soccer/sidebar/leagues/fl1/games",
    # "https://polymarket.com/sports/soccer/sidebar/leagues/ucl/games"
    
    # add more urls later, like europa league, etc.
]

# all leagues/competitions and their corresponding country/GSheet tab
# add more later, including Champions League, Europa League, World Cup, etc.
LEAGUE_TABS = {
    "epl": "England", # Premier League
    "lal": "Spain", # La Liga
    "sea": "Italy", # Serie A
    "bun": "Germany", # Bundesliga
    "fl1": "France", # Ligue 1
    "ucl": "Europe" # Champions League
}
