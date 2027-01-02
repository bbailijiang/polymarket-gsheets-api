# polymarket-gsheets-api
This is a little API I built to import data from Polymarket onto a Google Spreadsheet regarding soccer/football matches and the cost of contracts regarding wins/draws. 

This is also the first API that I ever have built, taking about a week to learn. 

Potential things to fix/optimize/implement/fix in the future:

    - Let the API automatically input wins/draws/losses outcomes in the manual input section so I don't have to. (* Currently in progress *)

    - Normalize team names into a standard format (eg. Tottenham Hotspur FC --> Tottenham) using a dict, currently needed for above bullet point.
    
    - Preinput dates and times and let the API run autonomously at those times in case I forget to.

    - Avoid looking through non-soccer related leagues to minimize search time (it's not that long, but based on debug prompts, it is an issue that happens)

    - start implementing things with PM-given league/match IDs for faster lookup
