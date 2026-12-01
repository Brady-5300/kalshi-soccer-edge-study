# Analysis scripts

Standalone Python 3 scripts (standard library only) behind three of the study's tests. Each downloads the public data it needs and caches it in a folder next to itself, so a rerun is fast. Run them from this folder.

| Script | Test | What it does |
|---|---|---|
| `kalshi_vs_betfair_by_league.py` | H3 | Kalshi's last bid/ask before kickoff vs Betfair Exchange closing odds, for 19 leagues |
| `pre_kickoff_price_jumps.py` | H5 | Finds 3¢+ moves in the two hours before kickoff and simulates trading after them |
| `possession_in_play.py` | H6 | Buys the possession favourite before kickoff and sells a few minutes into the match |

`kalshi_vs_betfair_by_league.py` also needs football-data.co.uk's season files in an `fd/` folder, one per league code used in the script (`E0`, `E1`, `SP1`, …):

```bash
mkdir fd
curl -L https://www.football-data.co.uk/mmz4281/2627/E1.csv -o fd/E1.csv
```

Kalshi's API only lists settled markets from roughly the last two months, so a rerun covers the most recent matches rather than exactly the Oct–Nov 2026 window in the write-up.

The tests of the model itself (H1), the EPL comparison (H2) and the lineup-speed backtest (H4) were run from exploratory scripts that weren't kept; the model and the live lineup-speed measurement are part of the Java engine in [`kalshi-epl-engine`](../../kalshi-epl-engine).
