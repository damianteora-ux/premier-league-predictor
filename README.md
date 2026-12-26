# Premier League predictor

A web page with win, draw and loss chances for upcoming Premier League games, a projected table and a running score of how the forecasts do.

- `site/` is the web page. `site/data.json` holds the latest forecasts.
- `model/update.py` collects results and recalculates everything.
- `.github/workflows/update.yml` runs it every morning and through the afternoon and evening. On match days each run also books the next one about 15 minutes later until all results are in.
- `model/managers.csv` needs a new line when a club changes manager. It only affects the managers table, not the forecasts.

The optional secret `FOOTBALL_DATA_KEY` (football-data.org) brings in results sooner.

Data: football-datasets, FPL Core Insights, vaastav/Fantasy-Premier-League, openfootball, football-data.org, Met Office, Wikipedia. Team news and rest days (all competitions) are shown but do not change the forecasts, because they did not improve past ones in testing.

`model/players_last_season.csv` holds last season's minutes, goals and expected goals, used for the goalscorer chances. Replace it, `model/history.csv` and the season settings in `model/update.py` each summer.

The combined forecast blends the model (30%) with average bookmakers' odds from Football-Data.co.uk (70%).
