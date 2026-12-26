# polymarket-gsheets-api
This is a little API I built to import data from Polymarket onto a Google Spreadsheet regarding soccer/football matches and the cost of contracts regarding wins/draws. 

This is also the first API that I ever have built, taking about a week to learn. 

Things to optimize/implement in the future:
    - Determine if an event has already been inserted into the gsheet to avoid doublecounting.

    - Preinput dates and times and let the API run autonomously at those times in case I forget to.
    
    - Avoid looking through non-soccer related leagues to minimize search time (it's not that long, but based on debug prompts, it is an issue that happens)
