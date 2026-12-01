from datetime import time
from pathlib import Path

from src.ai_review import build_prompt, review_html
from src.analysis import group_stats, month_trend, trade_rows
from src.charts import equity_chart, groups_chart, tp_rows_chart, trend_chart
from src.config import EmailConfig
from src.journal import read_journal
from src.mailer import build_message, charts_html
from src.report import build_month


def _november(journal_dir: Path):
    return build_month(read_journal(journal_dir), 2026, 11, 0.1, time(23, 30))


def test_group_stats_of_technical_pips(journal_dir: Path):
    stats = group_stats(_november(journal_dir)[2])
    assert (stats["wins"], stats["losses"]) == (2, 1)
    assert stats["net_profit"] == round(14.93 - 0.12 - 0.12 - 36.21 + 7.56, 2)
    assert stats["max_drawdown"] == -36.21
    assert stats["profit_factor"] == round((14.93 - 0.24 + 7.56) / 36.21, 2)
    rows = stats["tp_rows"]
    assert rows[4] == {"legs": 2, "tp": 1, "sl": 1, "breakeven": 0, "other": 0, "net": round(14.93 - 12.07, 2), "tp_rate": 0.5}
    assert rows[5]["breakeven"] == 1 and rows[5]["sl"] == 1
    assert set(stats["by_side"]) == {"BUY", "SELL"}


def test_not_executed_signals_are_not_in_tp_rows(journal_dir: Path):
    stats = group_stats(_november(journal_dir)[4])
    assert stats["tp_rows"] == {} and stats["not_executed"] == 1 and stats["open"] == 1


def test_trend_and_trade_rows(journal_dir: Path):
    journal = read_journal(journal_dir)
    trend = month_trend(
        {
            "2026-10": build_month(journal, 2026, 10, 0.1, time(23, 30)),
            "2026-11": build_month(journal, 2026, 11, 0.1, time(23, 30)),
        }
    )
    assert list(trend) == ["2026-10", "2026-11"]
    assert trend["2026-10"][1]["net_profit"] == 9.93
    rows = trade_rows(_november(journal_dir)[2])
    assert rows[0]["n"] == 1 and rows[0]["result"] == "Profit"


def test_charts_are_written(journal_dir: Path, tmp_path: Path):
    named = {"G2 Technical Pips": _november(journal_dir)[2], "G4 GOLD SNIPER": _november(journal_dir)[4]}
    out = tmp_path / "out"
    assert groups_chart(out / "g.png", "2026-11", named).stat().st_size > 0
    assert equity_chart(out / "e.png", "2026-11", named).stat().st_size > 0
    assert tp_rows_chart(out / "t.png", "2026-11", named).stat().st_size > 0
    assert trend_chart(out / "m.png", {"2026-11": {2: {"net_profit": 1}}}, {}) is None


def test_review_html_escapes_and_formats():
    html = review_html("## סיכום\n- **G2** הרוויחה <script>\nשורה")
    assert "<h3" in html and "<li><b>G2</b> הרוויחה &lt;script&gt;</li>" in html and "dir='rtl'" in html


def test_prompt_carries_numbers_and_context():
    prompt = build_prompt("2026-11", {"G2 Technical Pips": {"stats": {"net_profit": 12.5}}}, {}, "G2 בלייב")
    assert "12.5" in prompt and "G2 בלייב" in prompt and "S1" in prompt


def test_charts_are_inline_in_the_email(tmp_path: Path):
    png = tmp_path / "2026-11 chart groups.png"
    png.write_bytes(b"\x89PNG\r\n")
    cfg = EmailConfig(True, "gmail_api", "smtp.gmail.com", 587, "", "", "", ["me@example.com"])
    msg = build_message(cfg, "s", "<p>x</p>" + charts_html([png]), [], [png])
    raw = msg.as_string()
    assert "cid:chart0" in raw and "Content-ID: <chart0>" in raw
