# Crypto Risk Manager

Part of the **Crypto Market Analysis Toolkit** — dependency-free Python
programs for analyzing crypto markets (standard library only).

- **Fixed-fractional position sizing** — size so a stop-out loses a fixed
  percent of the portfolio.
- **Kelly criterion** sizing (half-Kelly by default) from win rate and
  average win/loss.
- **Stop-loss / take-profit levels** at 1R/2R/3R for long and short trades.
- **Monte Carlo Value-at-Risk** (95% and 99%, 1-day) with expected
  shortfall, using a seeded RNG for reproducible results.

## Usage

```bash
python3 main.py                 # uses bundled portfolio.json
python3 main.py --config my.json --json
```

## Tests

```bash
python3 -m unittest test_main -v
```
