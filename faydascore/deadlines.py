"""When a person must get an answer: disputes, human reviews of a refusal, and complaints.

Two rules, set with FAYDASCORE_ANSWER_RULE:
  "30 days"           calendar days, what US law gives a credit bureau to answer a dispute (the default)
  "10 working days"   what the National Bank's Regulatory Sandbox Directive asks for every complaint
                      during a sandbox test (FS/01/2026, Art. 16.2)

Working days are Monday to Friday, without Ethiopia's public holidays. Holidays that fall on a
fixed date are worked out here, most of them from the Ethiopian calendar. Holidays that move each
year with the moon or with Easter (Eid al-Fitr, Eid al-Adha, Mawlid, Good Friday, Easter Monday)
are announced each year, so they come from FAYDASCORE_HOLIDAYS as dates like 2027-03-30.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from functools import lru_cache

RULES = ("30 days", "10 working days")

# (Ethiopian month, day, name). Converted to the Gregorian date each year.
ETHIOPIAN_FIXED = ((1, 1, "Enkutatash, Ethiopian New Year"), (1, 17, "Meskel"), (5, 11, "Timket"),
                   (6, 23, "Adwa Victory Day"), (8, 27, "Patriots' Victory Day"), (9, 20, "Downfall of the Derg"))
# Genna (Christmas) is kept on 7 January, and Labour Day on 1 May.
GREGORIAN_FIXED = ((1, 7, "Genna"), (5, 1, "International Labour Day"))

_rule = os.environ.get("FAYDASCORE_ANSWER_RULE", "30 days")
_extra: frozenset[date] = frozenset()


def configure(rule: str | None = None, extra_holidays: str | list | None = None) -> None:
    """Set the rule and the year's moving holidays (comma-separated dates, or a list)."""
    global _rule, _extra
    if rule:
        if rule not in RULES:
            raise ValueError(f"FAYDASCORE_ANSWER_RULE is one of: {', '.join(RULES)}")
        _rule = rule
    if extra_holidays is not None:
        items = extra_holidays.split(",") if isinstance(extra_holidays, str) else extra_holidays
        _extra = frozenset(date.fromisoformat(str(x).strip()) for x in items if str(x).strip())


def rule() -> str:
    return _rule


@lru_cache(maxsize=64)
def fixed_holidays(year: int) -> frozenset[date]:
    from .i18n import to_ethiopian
    out = {date(year, m, d) for m, d, _ in GREGORIAN_FIXED}
    wanted = {(m, d) for m, d, _ in ETHIOPIAN_FIXED}
    day = date(year, 1, 1)
    while day.year == year:
        _, em, ed = to_ethiopian(day)
        if (em, ed) in wanted:
            out.add(day)
        day += timedelta(days=1)
    return frozenset(out)


def is_working_day(d: date) -> bool:
    return d.weekday() < 5 and d not in fixed_holidays(d.year) and d not in _extra


def answer_by(opened: str | datetime | date, rule_name: str | None = None) -> date:
    """The last day to answer, in Addis Ababa time (UTC+3)."""
    if isinstance(opened, str):
        opened = datetime.fromisoformat(opened)
    start = (opened + timedelta(hours=3)).date() if isinstance(opened, datetime) else opened
    r = rule_name or _rule
    if r == "30 days":
        return start + timedelta(days=30)
    day, left = start, 10
    while left:
        day += timedelta(days=1)
        if is_working_day(day):
            left -= 1
    return day


def within() -> str:
    """The rule in words, for the text shown to people and lenders."""
    return f"within {_rule}"
