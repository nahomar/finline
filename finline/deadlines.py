"""When a person must get an answer, under the National Bank of Ethiopia's rules.

  A disputed loan record      5 working days for the lender that sent it
                              (Credit Reference Bureau Directive CRB/02/2019, Art. 9.1-9.2)
  A complaint, or a request   10 working days, in writing, under a case number
  for a human review          (Financial Consumer Protection Directive FCP/01/2020, Art. 5.5.3;
                              Regulatory Sandbox Directive FS/01/2026, Art. 16.2)

These are far shorter than the 30 days US law gives a credit bureau, and they apply here.

Working days are Monday to Friday, without Ethiopia's public holidays. Holidays that fall on a
fixed date are worked out here, most of them from the Ethiopian calendar. Holidays that move each
year with the moon or with Easter (Eid al-Fitr, Eid al-Adha, Mawlid, Good Friday, Easter Monday)
are announced each year, so they come from the HOLIDAYS setting as dates like 2027-03-30.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache

WORKING_DAYS = {"record_dispute": 5}     # every other kind of case: 10 working days
DEFAULT_WORKING_DAYS = 10

# (Ethiopian month, day, name). Converted to the Gregorian date each year.
ETHIOPIAN_FIXED = ((1, 1, "Enkutatash, Ethiopian New Year"), (1, 17, "Meskel"), (5, 11, "Timket"),
                   (6, 23, "Adwa Victory Day"), (8, 27, "Patriots' Victory Day"), (9, 20, "Downfall of the Derg"))
# Genna (Christmas) is kept on 7 January, and Labour Day on 1 May.
GREGORIAN_FIXED = ((1, 7, "Genna"), (5, 1, "International Labour Day"))

_extra: frozenset[date] = frozenset()


def configure(extra_holidays: str | list | None = None) -> None:
    """Set the year's moving holidays (comma-separated dates, or a list)."""
    global _extra
    if extra_holidays is not None:
        items = extra_holidays.split(",") if isinstance(extra_holidays, str) else extra_holidays
        _extra = frozenset(date.fromisoformat(str(x).strip()) for x in items if str(x).strip())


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


def working_days(kind: str = "complaint") -> int:
    return WORKING_DAYS.get(kind, DEFAULT_WORKING_DAYS)


def answer_by(opened: str | datetime | date, kind: str = "complaint") -> date:
    """The last day to answer, counted in working days in Addis Ababa time (UTC+3)."""
    if isinstance(opened, str):
        opened = datetime.fromisoformat(opened)
    day = (opened + timedelta(hours=3)).date() if isinstance(opened, datetime) else opened
    left = working_days(kind)
    while left:
        day += timedelta(days=1)
        if is_working_day(day):
            left -= 1
    return day


def within(kind: str = "complaint") -> str:
    """The deadline in words, for the text shown to people and lenders."""
    return f"within {working_days(kind)} working days"
