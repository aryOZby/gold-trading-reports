"""PNG charts for the monthly email. Labels are English: matplotlib does not lay out Hebrew."""

from __future__ import annotations

from pathlib import Path

from .analysis import equity_curve, tp_rows
from .report import BREAKEVEN, LOSS, PROFIT, Trade, summarize

GREEN = "#2E7D32"
RED = "#C62828"
GREY = "#9E9E9E"


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    _plt().close(fig)
    return path


def equity_chart(path: Path, label: str, groups: dict[str, list[Trade]]) -> Path | None:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    drawn = False
    for name, trades in groups.items():
        curve = equity_curve(trades)
        if not curve:
            continue
        times, values = zip(*curve)
        ax.step(times, values, where="post", label=name, linewidth=1.8)
        drawn = True
    if not drawn:
        plt.close(fig)
        return None
    ax.axhline(0, color=GREY, linewidth=0.8)
    ax.set_title(f"{label} — cumulative net profit per group ($)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, path)


def groups_chart(path: Path, label: str, groups: dict[str, list[Trade]]) -> Path | None:
    names = [n for n, t in groups.items() if t]
    if not names:
        return None
    plt = _plt()
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.5))
    nets = [summarize(groups[n]).profit for n in names]
    left.barh(names, nets, color=[GREEN if v >= 0 else RED for v in nets])
    left.axvline(0, color=GREY, linewidth=0.8)
    left.set_title("Net profit ($)")
    left.invert_yaxis()
    results = [[t.result for t in groups[n]] for n in names]
    wins = [r.count(PROFIT) for r in results]
    losses = [r.count(LOSS) for r in results]
    even = [r.count(BREAKEVEN) for r in results]
    right.barh(names, wins, color=GREEN, label="Profit")
    right.barh(names, losses, left=wins, color=RED, label="Loss")
    right.barh(names, even, left=[w + l for w, l in zip(wins, losses)], color=GREY, label="Breakeven")
    right.set_title("Trades by result")
    right.invert_yaxis()
    right.set_yticklabels([])
    right.legend(fontsize=8)
    fig.suptitle(label)
    return _save(fig, path)


def tp_rows_chart(path: Path, label: str, groups: dict[str, list[Trade]]) -> Path | None:
    data = {n: tp_rows(t) for n, t in groups.items()}
    data = {n: r for n, r in data.items() if r}
    if not data:
        return None
    plt = _plt()
    rows = sorted({row for r in data.values() for row in r})
    width = 0.8 / len(data)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for i, (name, r) in enumerate(data.items()):
        xs = [row + (i - (len(data) - 1) / 2) * width for row in rows]
        ax.bar(xs, [100 * (r[row]["tp_rate"] or 0) if row in r else 0 for row in rows], width, label=name)
    ax.set_xticks(rows)
    ax.set_xticklabels([f"TP{row}" for row in rows])
    ax.set_ylabel("% of positions that hit their TP")
    ax.set_ylim(0, 100)
    ax.set_title(f"{label} — TP hit rate per TP row")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def trend_chart(path: Path, trend: dict[str, dict[int, dict]], names: dict[int, str]) -> Path | None:
    months = sorted(trend)
    if len(months) < 2:
        return None
    plt = _plt()
    groups = sorted({g for m in months for g in trend[m]})
    fig, ax = plt.subplots(figsize=(9, 4.5))
    xs = list(range(len(months)))
    for group in groups:
        ax.plot(
            xs,
            [trend[m].get(group, {}).get("net_profit", 0) for m in months],
            marker="o",
            label=f"G{group} {names.get(group, '')}".strip(),
        )
    ax.set_xticks(xs)
    ax.set_xticklabels(months)
    ax.axhline(0, color=GREY, linewidth=0.8)
    ax.set_title("Net profit per month ($)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    return _save(fig, path)
