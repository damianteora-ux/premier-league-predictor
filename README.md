# Premier League predictor

A web page with win, draw and loss chances for upcoming Premier League games, a projected table and a running score of how the forecasts do.

- `site/` is the web page. `site/data.json` holds the latest forecasts.
- `model/update.py` collects results and recalculates everything.
- `.github/workflows/update.yml` runs it. GitHub's timer is unreliable, so each run also books the next one: every 5 to 15 minutes around games, and at least every 5 hours when a game is within three days.
- `model/managers.csv` needs a new line when a club changes manager. It only affects the managers table, not the forecasts.

The optional secret `FOOTBALL_DATA_KEY` (football-data.org) brings in results sooner.

Data: football-datasets, FPL Core Insights, vaastav/Fantasy-Premier-League, openfootball, football-data.org, Met Office, Wikipedia. Team news and rest days (all competitions) are shown but do not change the forecasts, because they did not improve past ones in testing.

`model/players_last_season.csv` holds last season's minutes, goals and expected goals, used for the goalscorer chances. Replace it, `model/history.csv` and the season settings in `model/update.py` each summer.

The combined forecast blends the model (30%) with average bookmakers' odds from Football-Data.co.uk (70%).

## Fantasy football
`model/fantasy.py` forecasts every player's points for the next five gameweeks and picks the best £100m squad. `model/fantasy_last_season.csv` holds last season's totals and needs replacing each summer. Teams people enter are saved on their own phone, or carried in the link they share. Nothing is sent anywhere.

## Family scoreboard
Add a repository secret called `FANTASY_FAMILY` listing each person and their Fantasy Premier League team number, such as `Dad=123456, Ben=234567`. `model/family.py` reads their official teams and scores on every update. The names you choose, their players and scores appear on the public page; the team numbers don't. To add or remove someone, replace the whole list.
