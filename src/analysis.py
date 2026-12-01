"""Monthly statistics per group, for the charts and the AI review."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from .report import BREAKEVEN, LOSS, NOT_EXECUTED, OPEN, PROFIT, Trade, summarize

DECIDED = (PROFIT, LOSS, BREAKEVEN)

# Israel time, by the hour the first position opened.
SESSIONS = (("Asia 01-09", 1, 9), ("London 09-15", 9, 15), ("New York 15-23", 15, 23))


def _session(when: datetime) -> str:
    for name, start, end in SESSIONS:
        if start <= when.hour < end:
            return name
    return "Night 23-01"


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def equity_curve(trades: list[Trade]) -> list[tuple[datetime, float]]:
    """Cumulative net profit after each closed trade, in closing order."""
    total = 0.0
    curve = []
    for trade in sorted((t for t in trades if t.closed), key=lambda t: t.closed):
        total += trade.profit
        curve.append((trade.closed, round(total, 2)))
    return curve


def max_drawdown(curve: list[tuple[datetime, float]]) -> float:
    peak = 0.0
    worst = 0.0
    for _, value in curve:
        peak = max(peak, value)
        worst = min(worst, value - peak)
    return round(worst, 2)


def _bucket(trades: list[Trade]) -> dict:
    decided = [t for t in trades if t.result in DECIDED]
    wins = sum(1 for t in decided if t.result == PROFIT)
    return {
        "trades": len(decided),
        "wins": wins,
        "win_rate": _rate(wins, len(decided)),
        "net": round(sum(t.profit for t in decided), 2),
    }


def tp_rows(trades: list[Trade]) -> dict[int, dict]:
    """How the position on each TP row of the signal ended, over every executed trade.

    This is also the what-if per row: the net of a row is what trading only that TP would
    have made with the same lot.
    """
    rows: dict[int, dict] = defaultdict(lambda: {"legs": 0, "tp": 0, "sl": 0, "breakeven": 0, "other": 0, "net": 0.0})
    for trade in trades:
        if trade.result not in DECIDED:
            continue
        for leg in trade.legs:
            if leg.outcome.startswith(NOT_EXECUTED) or leg.outcome == OPEN:
                continue
            row = rows[leg.tp_row]
            row["legs"] += 1
            key = {"TP": "tp", "SL": "sl", BREAKEVEN: "breakeven"}.get(leg.outcome, "other")
            row[key] += 1
            row["net"] = round(row["net"] + leg.profit, 2)
    for row in rows.values():
        row["tp_rate"] = _rate(row["tp"], row["legs"])
    return dict(sorted(rows.items()))


def group_stats(trades: list[Trade]) -> dict:
    s = summarize(trades)
    decided = [t for t in trades if t.result in DECIDED]
    wins = [t.profit for t in decided if t.result == PROFIT]
    losses = [t.profit for t in decided if t.result == LOSS]
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    curve = equity_curve(decided)
    by_side = defaultdict(list)
    by_strategy = defaultdict(list)
    by_session = defaultdict(list)
    for trade in decided:
        by_side[trade.side].append(trade)
        by_strategy[f"S{trade.strategy}"].append(trade)
        if trade.opened:
            by_session[_session(trade.opened)].append(trade)
    return {
        "signals": s.trades,
        "executed": s.executed,
        "not_executed": s.not_executed,
        "open": s.open,
        "wins": s.wins,
        "losses": s.losses,
        "breakeven": s.breakeven,
        "win_rate": s.win_rate and round(s.win_rate, 3),
        "net_profit": s.profit,
        "avg_win": round(gross_win / len(wins), 2) if wins else None,
        "avg_loss": round(-gross_loss / len(losses), 2) if losses else None,
        "best_trade": max((t.profit for t in decided), default=None),
        "worst_trade": min((t.profit for t in decided), default=None),
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss else None,
        "max_drawdown": max_drawdown(curve),
        "by_side": {k: _bucket(v) for k, v in sorted(by_side.items())},
        "by_strategy": {k: _bucket(v) for k, v in sorted(by_strategy.items())},
        "by_session": {k: _bucket(v) for k, v in sorted(by_session.items())},
        "tp_rows": tp_rows(trades),
    }


def trade_rows(trades: list[Trade]) -> list[dict]:
    """One compact line per signal, so the review can point at single trades."""
    return [
        {
            "n": t.number,
            "strategy": t.strategy,
            "side": t.side,
            "placed": t.placed.strftime("%d.%m %H:%M"),
            "positions": len(t.legs),
            "lot": t.lot,
            "entry": t.entry,
            "sl": t.sl,
            "result": t.result,
            "tp_hits": t.tp_hits,
            "net": t.profit,
            "outcomes": t.outcomes,
        }
        for t in trades
    ]


def month_trend(by_month: dict[str, dict[int, list[Trade]]]) -> dict[str, dict[int, dict]]:
    """Net, signals and win rate per group for each month, oldest first."""
    out: dict[str, dict[int, dict]] = {}
    for label in sorted(by_month):
        out[label] = {}
        for group, trades in sorted(by_month[label].items()):
            s = summarize(trades)
            out[label][group] = {
                "signals": s.trades,
                "net_profit": s.profit,
                "win_rate": s.win_rate and round(s.win_rate, 3),
            }
    return out
