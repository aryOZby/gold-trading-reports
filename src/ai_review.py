"""Monthly written review of the numbers by an OpenAI model. Advice only: nothing is changed."""

from __future__ import annotations

import json
import re
from html import escape

from .config import AiConfig

STRATEGIES = {
    "S1": "Market entry, positions only on the last 3 TPs of the signal, SL to entry when the 3rd TP from the end is hit",
    "S2": "Market entry, one position per TP, SL to entry after TP1",
    "S3": "Limit order at the signal entry, one position per TP",
    "S6": "One position only",
    "S8": "Market entry, positions only on the last 2 TPs of the signal, SL to entry when the 2nd TP from the end is hit",
    "S9": "Same as S1 but positions only on the last 2 TPs, SL to entry when the 2nd TP from the end is hit; run to compare with S1",
}

SYSTEM = """אתה אנליסט מסחר מנוסה שבודק את תוצאות החודש של מערכת שמעתיקה איתותי זהב (XAUUSD) מקבוצות טלגרם.
כל קבוצה (G) נסחרת לפי אסטרטגיה (S) משלה. אתה מקבל רק מספרים שחושבו מהיסטוריית העסקאות בפועל.

כללים:
- כתוב בעברית, קצר וברור, למי שמחליט אם לשנות הגדרות.
- הסתמך רק על הנתונים. כשיש מעט עסקאות (פחות מ-10 בקבוצה), אמור שהמסקנה חלשה.
- אל תמציא מספרים. כל מספר שאתה כותב חייב להופיע בנתונים או לנבוע מהם בחישוב פשוט.
- tp_rows מראה איך נגמרה הפוזיציה של כל שורת TP. ה-net של שורה הוא כמה היה מרוויחים אם היו סוחרים רק בה, באותו לוט.
  השתמש בזה כדי להעריך אם אסטרטגיה אחרת הייתה טובה יותר, ואמור שזו הערכה (פוזיציות על שורות שלא נפתחו לא ידועות).
- ההמלצות הן הצעות לשיקול בלבד.

מבנה התשובה (Markdown פשוט: כותרות ##, תבליטים -, הדגשה **):
## סיכום החודש
## לפי קבוצה
(לכל קבוצה: מה עבד, מה לא, ומה לדעתך לעשות: להשאיר, לשנות אסטרטגיה, לשנות לוט, או לכבות)
## מגמה מול חודשים קודמים
## המלצות עיקריות
(3 עד 5 תבליטים, מהחשוב ביותר)"""


def build_prompt(label: str, groups: dict, trend: dict, context: str) -> str:
    payload = {
        "month": label,
        "strategies": STRATEGIES,
        "groups": groups,
        "previous_months": trend,
    }
    text = f"נתוני החודש {label}:\n```json\n{json.dumps(payload, ensure_ascii=False, default=str)}\n```"
    if context.strip():
        text += f"\n\nהערות מהצוות:\n{context.strip()}"
    return text


def review(cfg: AiConfig, prompt: str) -> str:
    if not cfg.api_key:
        raise ValueError("OPENAI_API_KEY is missing in .env")
    from openai import OpenAI

    client = OpenAI(api_key=cfg.api_key, timeout=cfg.timeout_sec)
    response = client.chat.completions.create(
        model=cfg.model,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
    )
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise ValueError("the model returned an empty review")
    return text


def _inline(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))


def review_html(text: str) -> str:
    """The model's Markdown as right-to-left HTML. Its text is escaped; only these tags are made."""
    html = []
    in_list = False
    for line in text.splitlines():
        line = line.strip()
        bullet = re.match(r"^[-*•]\s+(.*)", line)
        if bullet:
            if not in_list:
                html.append("<ul>")
                in_list = True
            html.append(f"<li>{_inline(bullet.group(1))}</li>")
            continue
        if in_list:
            html.append("</ul>")
            in_list = False
        heading = re.match(r"^#{1,6}\s+(.*)", line)
        if heading:
            html.append(f"<h3 style='margin:14px 0 4px'>{_inline(heading.group(1))}</h3>")
        elif line:
            html.append(f"<p style='margin:4px 0'>{_inline(line)}</p>")
    if in_list:
        html.append("</ul>")
    return (
        "<div dir='rtl' style='text-align:right;font-family:Arial;font-size:14px'>"
        + "".join(html)
        + "<p style='color:#777;font-size:12px'>הניתוח נכתב אוטומטית על ידי AI מתוך המספרים בדוח. אלו הצעות לשיקול בלבד.</p></div>"
    )
