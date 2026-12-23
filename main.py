#!/usr/bin/env python3
"""Crypto Risk Manager.

Position sizing (fixed-fractional and Kelly criterion), stop-loss /
take-profit levels from a reward:risk ratio, and a seeded Monte Carlo
estimate of portfolio Value-at-Risk (VaR) and Expected Shortfall.

Part of the Crypto Market Analysis Toolkit. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys


def fixed_fractional_size(
    portfolio_value: float, risk_pct: float, entry_price: float, stop_price: float
) -> dict:
    """Size a position so hitting the stop loses risk_pct of the portfolio."""
    if portfolio_value <= 0 or entry_price <= 0:
        raise ValueError("portfolio_value and entry_price must be positive")
    risk_per_unit = abs(entry_price - stop_price)
    if risk_per_unit == 0:
        raise ValueError("stop_price must differ from entry_price")
    risk_amount = portfolio_value * risk_pct / 100.0
    quantity = risk_amount / risk_per_unit
    position_value = quantity * entry_price
    return {
        "risk_amount": round(risk_amount, 2),
        "risk_per_unit": round(risk_per_unit, 4),
        "quantity": round(quantity, 8),
        "position_value": round(position_value, 2),
        "position_pct_of_portfolio": round(position_value / portfolio_value * 100, 2),
        "leverage_needed": round(position_value / portfolio_value, 3),
    }


def kelly_fraction(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """Kelly fraction f* = W - (1-W)/R, floored at 0 (never bet negative)."""
    if not 0 <= win_rate <= 1:
        raise ValueError("win_rate must be between 0 and 1")
    if avg_win <= 0 or avg_loss <= 0:
        raise ValueError("avg_win and avg_loss must be positive")
    payoff_ratio = avg_win / avg_loss
    fraction = win_rate - (1 - win_rate) / payoff_ratio
    return max(0.0, fraction)


def kelly_size(
    portfolio_value: float, win_rate: float, avg_win: float, avg_loss: float,
    fraction_of_kelly: float = 0.5,
) -> dict:
    """Half-Kelly by default: full Kelly is notoriously aggressive."""
    full = kelly_fraction(win_rate, avg_win, avg_loss)
    used = full * fraction_of_kelly
    return {
        "full_kelly_pct": round(full * 100, 2),
        "used_kelly_pct": round(used * 100, 2),
        "suggested_allocation": round(portfolio_value * used, 2),
    }


def stop_take_profit_levels(
    entry_price: float, stop_price: float, reward_risk: float = 2.0
) -> dict:
    """Take-profit price(s) for 1R/2R/3R given entry and stop (long or short)."""
    if reward_risk <= 0:
        raise ValueError("reward_risk must be positive")
    risk = entry_price - stop_price  # positive for long, negative for short
    if risk == 0:
        raise ValueError("stop_price must differ from entry_price")
    direction = "long" if risk > 0 else "short"
    levels = {
        f"take_profit_{r}r": round(entry_price + risk * r, 4) for r in (1, 2, 3)
    }
    return {
        "direction": direction,
        "entry_price": entry_price,
        "stop_price": stop_price,
        "risk_per_unit": round(abs(risk), 4),
        "stop_distance_pct": round(abs(risk) / entry_price * 100, 2),
        **levels,
        "planned_take_profit": round(entry_price + risk * reward_risk, 4),
        "planned_reward_risk": reward_risk,
    }


def monte_carlo_var(
    portfolio_value: float,
    positions: list[dict],
    simulations: int = 10_000,
    confidence: float = 0.95,
    seed: int = 42,
    horizon_days: int = 1,
) -> dict:
    """Monte Carlo VaR assuming independent normal daily returns per asset.

    positions: [{symbol, weight, daily_volatility}] with weights summing
    to ~1. Returns are simulated with a seeded RNG for reproducibility.
    """
    if not positions:
        raise ValueError("positions must not be empty")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    total_weight = sum(p["weight"] for p in positions)
    rng = random.Random(seed)
    horizon_scale = math.sqrt(horizon_days)
    losses: list[float] = []
    for _ in range(simulations):
        portfolio_return = 0.0
        for p in positions:
            weight = p["weight"] / total_weight
            asset_return = rng.gauss(0.0, p["daily_volatility"] * horizon_scale)
            portfolio_return += weight * asset_return
        losses.append(-portfolio_return * portfolio_value)
    losses.sort()
    var_index = min(simulations - 1, int(confidence * simulations))
    var = losses[var_index]
    tail = losses[var_index:]
    expected_shortfall = sum(tail) / len(tail) if tail else var
    return {
        "simulations": simulations,
        "confidence_pct": confidence * 100,
        "horizon_days": horizon_days,
        "var": round(var, 2),
        "var_pct_of_portfolio": round(var / portfolio_value * 100, 2),
        "expected_shortfall": round(expected_shortfall, 2),
        "worst_simulated_loss": round(losses[-1], 2),
    }


def build_report(cfg: dict) -> dict:
    return {
        "fixed_fractional": fixed_fractional_size(
            cfg["portfolio_value"], cfg["risk_pct"], cfg["entry_price"], cfg["stop_price"]
        ),
        "kelly": kelly_size(
            cfg["portfolio_value"], cfg["win_rate"], cfg["avg_win"], cfg["avg_loss"]
        ),
        "levels": stop_take_profit_levels(
            cfg["entry_price"], cfg["stop_price"], cfg.get("take_profit_rr", 2.0)
        ),
        "monte_carlo_var_95": monte_carlo_var(cfg["portfolio_value"], cfg["positions"]),
        "monte_carlo_var_99": monte_carlo_var(
            cfg["portfolio_value"], cfg["positions"], confidence=0.99
        ),
    }


def format_text(report: dict, cfg: dict) -> str:
    ff, k, lv = report["fixed_fractional"], report["kelly"], report["levels"]
    v95, v99 = report["monte_carlo_var_95"], report["monte_carlo_var_99"]
    return "\n".join(
        [
            "=== Crypto Risk Report ===",
            f"Portfolio: ${cfg['portfolio_value']:,.2f}  "
            f"Entry: {cfg['entry_price']:,.2f}  Stop: {cfg['stop_price']:,.2f}",
            "",
            f"Fixed-fractional ({cfg['risk_pct']}% risk): risk ${ff['risk_amount']:,.2f}, "
            f"quantity {ff['quantity']}, position ${ff['position_value']:,.2f} "
            f"({ff['position_pct_of_portfolio']:.2f}% of portfolio)",
            f"Kelly: full {k['full_kelly_pct']:.2f}%, half-Kelly {k['used_kelly_pct']:.2f}% "
            f"-> allocation ${k['suggested_allocation']:,.2f}",
            f"Levels ({lv['direction']}): stop {lv['stop_price']:,.2f} "
            f"({lv['stop_distance_pct']:.2f}% away), TP 1R {lv['take_profit_1r']:,.2f}, "
            f"2R {lv['take_profit_2r']:,.2f}, 3R {lv['take_profit_3r']:,.2f}",
            "",
            f"Monte Carlo VaR 95% (1d, {v95['simulations']} sims): "
            f"${v95['var']:,.2f} ({v95['var_pct_of_portfolio']:.2f}%), "
            f"expected shortfall ${v95['expected_shortfall']:,.2f}",
            f"Monte Carlo VaR 99% (1d): ${v99['var']:,.2f} "
            f"({v99['var_pct_of_portfolio']:.2f}%), "
            f"expected shortfall ${v99['expected_shortfall']:,.2f}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Crypto position sizing and VaR.")
    parser.add_argument("--config", default=os.path.join(here, "portfolio.json"))
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    with open(args.config, encoding="utf-8") as fh:
        cfg = json.load(fh)
    report = build_report(cfg)
    print(json.dumps(report, indent=2) if args.json else format_text(report, cfg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
