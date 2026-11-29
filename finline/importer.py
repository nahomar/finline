"""Read a lender's loan file in the layout its own system makes, and turn it into FINline's rows.

Banks export from core banking systems (Temenos T24, Oracle Flexcube, Infosys Finacle and others).
Microfinance institutions and SACCOs often keep Excel sheets saved as CSV. Each names its columns,
writes its dates and writes its amounts in its own way. This module reads them into the one shape
FINline uses: one row per instalment, with fin, loan_id, principal, opened, due, amount and paid.

What it reads:
  separators   comma, semicolon, tab or pipe; a UTF-8 byte order mark; Excel's "sep=;" first line
  columns      English names from core banking systems and spreadsheets, and common Amharic headers
               (SYNONYMS below). Case, spaces, underscores, dots and other punctuation do not matter.
  dates        2026-05-31, 20260531, 31/05/2026, 31-05-2026, 31.05.2026, 31-May-2026 (or 31-MAY-26),
               a time after the date, and the Ethiopian calendar: 21/09/2018 or 2018-09-21 when the
               profile says so, any date marked "E.C." or "ዓ.ም", and Ethiopian month names (ግንቦት 21 2018).
               Slashed dates are read day first unless the profile says month first.
  amounts      3000, 3,000.00, "Br 3,000", "ETB 3000", "3,000 ብር"; a decimal comma (3.000,50) if the profile says so
  statuses     the lender's words (Active, Closed, Written off, Rescheduled, In arrears, NPL ...) mapped to
               FINline's statuses (models.STATUSES), and borrower or guarantor words to models.ROLES

A profile says how to read one institution's file: the separator, which column is which, the calendar,
the order of day and month, and what its status words mean. `suggest_profile` proposes one from the
file; the institution saves it, corrects it if needed, and gives it to its connector (`--profile`).
A word that could mean two things (for example "Settled", which in some systems means fully paid and
in FINline means accepted for less) is never guessed: the profile must say what it means.

A file already in FINline's own format (the seven columns by their own names) is read exactly as
before: dates YYYY-MM-DD, plain numbers and FINline's own status words.

Only files with one row per instalment are read. A file with one row per loan and a days-past-due
column is recognised and the check says what to send instead; FINline does not score from it.

Nothing here keeps a file. In real use the file stays with the lender: the connector reads it in the
lender's own building (connector_server.py). FINline only checks files during onboarding and in the
lender console, and keeps nothing from them.

    python -m finline.importer suggest loans.csv > profile.json
    python -m finline.importer check loans.csv [--profile profile.json]
"""
from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date

from .i18n import MONTHS_AM, MONTHS_EN, from_ethiopian, to_ethiopian
from .identity import valid_fin
from .models import ROLES, STATUSES, Instalment, Loan

REQUIRED = ("fin", "loan_id", "principal", "opened", "due", "amount", "paid")
OPTIONAL = ("balance", "limit", "status", "role", "group_id")
FIELDS = REQUIRED + OPTIONAL
DATE_FIELDS = ("opened", "due", "paid")
NUMBER_FIELDS = ("principal", "amount", "balance", "limit")
DELIMITERS = (",", ";", "\t", "|")
PROFILE_VERSION = 1
MAX_PROBLEMS = 25
EVIDENCE_ROWS = 5000

MEANS = {"fin": "the 12-digit Fayda number", "loan_id": "your number for the loan", "principal": "the amount lent",
         "opened": "the day the loan was given", "due": "the day this instalment fell due",
         "amount": "the amount of this instalment", "paid": "the day it was paid (empty if not yet)",
         "balance": "the amount still owed today", "limit": "the credit limit", "status": "the loan's status",
         "role": "borrower or guarantor", "group_id": "the borrowing group, for group loans"}

# Column names by FINline field. Exact matches only, after _norm: a near miss is left for the profile,
# never guessed. Core banking names come from the systems' published field names; check them with the
# institution's IT team. Amharic headers are common spreadsheet wording, to be confirmed with lenders.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "fin": ("fin", "fin number", "fayda", "fayda number", "fayda no", "fayda id", "fayda id number", "fayda fin",
            "national id", "national id number", "national id no", "nid", "nid number", "national identification number",
            "የፋይዳ ቁጥር", "ፋይዳ ቁጥር", "ፋይዳ", "የፋይዳ መለያ ቁጥር", "ብሔራዊ መታወቂያ ቁጥር", "የብሔራዊ መታወቂያ ቁጥር"),
    "loan_id": ("loan id", "loan number", "loan no", "loan ref", "loan reference", "loan code", "loan account",
                "loan account number", "loan account no", "account number", "account no", "acct no", "account id",
                "contract id", "contract number", "contract ref no", "contract reference", "arrangement id", "arrangement",
                "facility id", "ld id", "ld contract id", "foracid",
                "የብድር ቁጥር", "የብድር መለያ ቁጥር", "የብድር ሂሳብ ቁጥር", "የሂሳብ ቁጥር", "የውል ቁጥር"),
    "principal": ("principal", "principal amount", "loan principal", "loan amount", "amount lent", "amount disbursed",
                  "disbursed amount", "disbursement amount", "amount financed", "approved amount", "sanctioned amount",
                  "sanction amount", "original amount", "original principal", "loan size", "dis amt", "disb amt",
                  "የብድር መጠን", "የተሰጠ ብድር", "የተሰጠው ብድር", "የተለቀቀ ብድር", "ዋና ገንዘብ"),
    "opened": ("opened", "open date", "opening date", "date opened", "disbursement date", "disbursed date", "date disbursed",
               "disbursed on", "disbursal date", "start date", "loan date", "loan start date", "account open date",
               "acct opn date", "booking date", "book date", "drawdown date", "issue date", "date issued", "release date",
               "የተሰጠበት ቀን", "ብድሩ የተሰጠበት ቀን", "የተለቀቀበት ቀን", "ብድሩ የተለቀቀበት ቀን", "የብድር ቀን"),
    "due": ("due", "due date", "date due", "instalment date", "installment date", "instalment due date",
            "installment due date", "schedule date", "scheduled date", "schedule due date", "scheduled payment date",
            "payment due date", "repayment due date", "expected payment date", "demand date", "dmd date", "dmd eff date",
            "የሚከፈልበት ቀን", "መከፈል ያለበት ቀን", "የመክፈያ ቀን", "የሚከፈልበት ጊዜ"),
    "amount": ("amount", "instalment amount", "installment amount", "amount due", "due amount", "instalment due",
               "installment due", "scheduled amount", "schedule amount", "repayment amount", "demand amount", "dmd amt",
               "emi", "emi amount", "total due", "amount to pay",
               "የክፍያ መጠን", "የሚከፈል መጠን", "የሚከፈለው መጠን", "የሚከፈል ገንዘብ", "ወርሃዊ ክፍያ"),
    "paid": ("paid", "paid date", "date paid", "paid on", "actual payment date", "payment received date", "date received",
             "received date", "settlement date", "settled date", "repaid date", "repaid on", "collection date",
             "receipt date", "payment made date", "last adj date",
             "የተከፈለበት ቀን", "የከፈለበት ቀን", "ክፍያ የተፈጸመበት ቀን", "የተከፈለበት"),
    "balance": ("balance", "outstanding", "outstanding balance", "outstanding amount", "outstanding principal",
                "principal outstanding", "loan balance", "current balance", "balance outstanding", "total outstanding",
                "os balance", "remaining balance", "ቀሪ ሂሳብ", "ቀሪ ዕዳ", "ቀሪ ብድር", "ያልተከፈለ ቀሪ"),
    "limit": ("limit", "credit limit", "sanctioned limit", "sanction limit", "approved limit", "overdraft limit",
              "od limit", "facility limit", "የብድር ጣሪያ", "የብድር ገደብ"),
    "status": ("status", "loan status", "account status", "loan state", "classification", "loan classification",
               "asset classification", "ሁኔታ", "የብድር ሁኔታ", "የብድሩ ሁኔታ"),
    "role": ("role", "party role", "customer role", "borrower role", "relationship", "ሚና"),
    "group_id": ("group id", "group", "group number", "group no", "group code", "solidarity group", "የቡድን ቁጥር", "ቡድን"),
}
# "Payment date" means the due date in some systems and the day it was paid in others. It is read as
# the day it was paid only when another column is clearly the due date.
MAYBE_PAID = ("payment date", "repayment date", "date of payment", "pay date", "የክፍያ ቀን")
# Signs of a file with one row per loan, which FINline cannot score from.
DAYS_PAST_DUE = ("days past due", "dpd", "days in arrears", "arrears days", "days overdue", "overdue days", "days late")
# The lender's own customer number is not the Fayda number.
CUSTOMER_NUMBER = ("customer id", "customer number", "customer no", "cif", "cif id", "client id", "client number",
                   "client no", "member id", "member number", "member no", "customer", "የደንበኛ ቁጥር", "የአባል ቁጥር")

# Status words by FINline status. Words about lateness alone (In arrears, NPL, Substandard ...) are read
# as normal: FINline takes lateness from the payment dates, so the status adds nothing and invents nothing.
STATUS_WORDS: dict[str, tuple[str, ...]] = {
    "normal": ("normal", "active", "current", "open", "opened", "performing", "regular", "standard", "pass", "running",
               "disbursed", "closed", "close", "fully paid", "paid", "paid off", "paid up", "repaid", "fully repaid",
               "matured", "liquidated", "liqd", "norm", "cur", "ok", "good", "complete", "completed",
               "ንቁ", "መደበኛ", "የተዘጋ", "ተዘግቷል", "የተከፈለ", "ተከፍሏል", "ሙሉ በሙሉ የተከፈለ", "በሂደት ላይ"),
    "restructured": ("restructured", "restructure", "rescheduled", "reschedule", "refinanced", "renegotiated",
                     "restructured loan", "rescheduled loan", "እንደገና የተዋቀረ", "የተራዘመ", "ጊዜው የተራዘመ"),
    "settled": ("settled for less", "partial settlement", "short settlement", "compromise settlement", "compromised",
                "one time settlement", "ots", "settled with discount", "discounted settlement"),
    "written_off": ("written off", "write off", "writeoff", "charged off", "charge off", "chargeoff", "written off loan"),
    "in_collection": ("in collection", "in collections", "collection", "collections", "legal", "legal action",
                      "litigation", "in litigation", "under litigation", "recovery", "under recovery", "in recovery",
                      "court", "foreclosure", "በፍርድ ቤት", "በሕግ"),
}
LATENESS_WORDS = ("in arrears", "arrears", "arrear", "overdue", "past due", "late", "delinquent", "npl", "non performing",
                  "non performing loan", "special mention", "watch", "substandard", "sub standard", "doubtful", "pdo",
                  "ያለፈበት", "ውዝፍ")
AMBIGUOUS_STATUS = {
    "settled": "In some systems 'settled' means fully paid (use normal); in FINline it means the lender accepted "
               "less than was owed (use settled).",
    "loss": "A loan classed as loss may be written off (use written_off) or still being collected (use in_collection).",
}
ROLE_WORDS: dict[str, tuple[str, ...]] = {
    "borrower": ("borrower", "main borrower", "primary borrower", "primary", "applicant", "self", "own", "member",
                 "group member", "client", "customer", "debtor", "ተበዳሪ", "አባል"),
    "guarantor": ("guarantor", "loan guarantor", "surety", "guarantee", "ዋስ", "ዋስትና ሰጪ", "ዋስ የሆነ"),
}
NO_DATE = ("", "-", "--", "n/a", "na", "null", "none", "nil", "0", "00000000", "unpaid", "not paid", "ያልተከፈለ", "አልተከፈለም")

GREG_MONTHS = {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4, "may": 5,
               "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
               "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12}
ETH_MONTH_VARIANTS = {"tekemt": 2, "tikemt": 2, "tiqimt": 2, "hedar": 3, "tahesas": 4, "tahisas": 4, "ter": 5,
                      "miyazya": 8, "miyazia": 8, "genbot": 9, "nehasse": 12, "pagumen": 13, "pagumie": 13,
                      "ህዳር": 3, "ታህሳስ": 4, "ታኅሳስ": 4, "ታህሣሥ": 4, "ሚያዚያ": 8, "ሃምሌ": 11, "ነሃሴ": 12, "ጳጉሜ": 13}
FILLER_WORDS = ("ቀን", "of", "the")


def _norm(s: str) -> str:
    """'Disbursement_Date ' and 'DISBURSEMENT.DATE' both become 'disbursementdate'."""
    return re.sub(r"[\W_]+", "", s.casefold())


def _index(table: dict[str, tuple[str, ...]]) -> dict[str, str]:
    return {_norm(word): key for key, words in table.items() for word in words}


HEADER_INDEX = _index(SYNONYMS)
STATUS_INDEX = {**_index(STATUS_WORDS), **{_norm(w): "normal" for w in LATENESS_WORDS},
                **{_norm(s): s for s in STATUSES if s != "settled"}}
ROLE_INDEX = {**_index(ROLE_WORDS), **{_norm(r): r for r in ROLES}}
ETH_MONTHS = {**{_norm(m): i for i, m in enumerate(MONTHS_EN, start=1)},
              **{_norm(m): i for i, m in enumerate(MONTHS_AM, start=1)}, **ETH_MONTH_VARIANTS}
_MAYBE_PAID, _DPD, _CUSTOMER = ({_norm(w) for w in ws} for ws in (MAYBE_PAID, DAYS_PAST_DUE, CUSTOMER_NUMBER))
_LATENESS = {_norm(w) for w in LATENESS_WORDS}
_NO_DATE = {_norm(w) for w in NO_DATE}
_EC_MARK = re.compile(r"(?i)(?:(?<=[\s\d(])|^)\(?\s*(?:e\.?\s?c\.?|ዓ\.?\s?ም\.?|ዓ\s?/\s?ም)\s*\)?\s*$")
_GC_MARK = re.compile(r"(?i)(?:(?<=[\s\d(])|^)\(?\s*g\.?\s?c\.?\s*\)?\s*$")
_TIME = re.compile(r"(?i)(?:[T\s]+)[0-9]{1,2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?\s*(?:am|pm)?\s*$")
_TOKENS = re.compile(r"[0-9]+|[^\W\d_]+")
_CURRENCY = re.compile(r"(?i)^(?:etb|birr|br\.?|ብር)\s*|\s*(?:etb|birr|br\.?|ብር)$")


def _header_field(header: str) -> tuple[str | None, str | None]:
    """(FINline field, calendar the header names) for one column header."""
    n = _norm(header)
    if n in HEADER_INDEX:
        return HEADER_INDEX[n], None
    for mark, calendar in (("ዓም", "ethiopian"), ("ec", "ethiopian"), ("gc", "gregorian")):
        if n.endswith(mark) and HEADER_INDEX.get(n[: -len(mark)]) in DATE_FIELDS:
            return HEADER_INDEX[n[: -len(mark)]], calendar
        if n.endswith(mark) and n[: -len(mark)] in _MAYBE_PAID:
            return "?paid", calendar
    if n in _MAYBE_PAID:
        return "?paid", None
    return None, None


# ---- values ---------------------------------------------------------------------------------------
def parse_number(raw: str, decimal: str = ".") -> float | None:
    """'Br 3,000.00' -> 3000.0. None if it is not a number. Thousands separators must group by three."""
    s = (raw or "").strip()
    if not s:
        return None
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").strip()
    for _ in range(2):
        s = _CURRENCY.sub("", s).strip()
    s = s.replace(" ", "").replace(" ", "").replace(" ", "").replace("'", "")
    if s.startswith("-") or s.endswith("-"):
        negative, s = not negative, s.strip("-")
    thousands = "," if decimal == "." else "."
    whole, sep, frac = s.partition(decimal)
    if thousands in whole:
        if not re.fullmatch(r"[0-9]{1,3}(?:" + re.escape(thousands) + r"[0-9]{3})+", whole):
            return None
        whole = whole.replace(thousands, "")
    if not re.fullmatch(r"[0-9]*", whole) or not re.fullmatch(r"[0-9]*", frac) or not (whole or frac) or (sep and not frac):
        return None
    value = float(f"{whole or 0}.{frac or 0}")
    return -value if negative else value


def _year(token: str) -> int | None:
    if len(token) == 4:
        return int(token)
    if len(token) == 2:                       # 26 -> 2026, 97 -> 1997, as spreadsheets and Oracle read them
        return 2000 + int(token) if int(token) < 50 else 1900 + int(token)
    return None


def parse_date(raw: str, calendar: str = "gregorian", order: str = "dmy") -> tuple[date | None, str | None]:
    """(the Gregorian date, None) or (None, why not). The calendar and order are the profile's; a value marked
    E.C. or ዓ.ም, or written with an Ethiopian month name, is Ethiopian whatever the profile says."""
    s = (raw or "").strip()
    if _EC_MARK.search(s):
        calendar, s = "ethiopian", _EC_MARK.sub("", s).strip()
    elif _GC_MARK.search(s):
        calendar, s = "gregorian", _GC_MARK.sub("", s).strip()
    s = _TIME.sub("", s).strip()
    if not s or re.search(r"[^\w\s/.,\-]", s):
        return None, "unreadable"
    tokens = [t for t in _TOKENS.findall(s) if _norm(t) not in FILLER_WORDS]
    words = [i for i, t in enumerate(tokens) if not t[0].isdigit()]
    if len(words) > 1:
        return None, "unreadable"
    y = m = d = None
    if words:
        i = words[0]
        name = _norm(tokens[i])
        if name in GREG_MONTHS:
            calendar, m = "gregorian", GREG_MONTHS[name]
        elif name in ETH_MONTHS:
            calendar, m = "ethiopian", ETH_MONTHS[name]
        else:
            return None, "unreadable"
        nums = [t for j, t in enumerate(tokens) if j != i]
        if len(nums) != 2:
            return None, "unreadable"
        if len(nums[0]) == 4:                          # 2026 May 31
            y, d = int(nums[0]), int(nums[1])
        elif len(nums[1]) in (2, 4) and len(nums[0]) <= 2:   # 31 May 2026, May 31 2026, 31-MAY-26
            d, y = int(nums[0]), _year(nums[1])
        else:
            return None, "unreadable"
    else:
        if len(tokens) == 1 and len(tokens[0]) == 8:   # 20260531
            t = tokens[0]
            tokens = [t[:4], t[4:6], t[6:]] if 1800 <= int(t[:4]) <= 2200 else [t[:2], t[2:4], t[4:]]
        if len(tokens) != 3:
            return None, "unreadable"
        a, b, c = tokens
        if len(a) == 4 and len(b) <= 2 and len(c) <= 2:
            y, m, d = int(a), int(b), int(c)
        elif len(a) <= 2 and len(b) <= 2 and len(c) in (2, 4):
            y = _year(c)
            d, m = (int(a), int(b)) if order == "dmy" else (int(b), int(a))
        else:
            return None, "unreadable"
    if y is None or m is None or d is None:
        return None, "unreadable"
    try:
        return (from_ethiopian(y, m, d) if calendar == "ethiopian" else date(y, m, d)), None
    except ValueError as exc:
        if calendar == "ethiopian":
            return None, f"not a real date in the Ethiopian calendar ({exc})"
        return None, "not a real date"


def _fin(raw: str) -> str:
    v = (raw or "").strip().replace(" ", "").replace("-", "").replace(" ", "")
    return v.split(".")[0] if re.fullmatch(r"[0-9]{12}\.0+", v) else v


# ---- the file ------------------------------------------------------------------------------------
def _text(text: str) -> str:
    return text.lstrip("\ufeff")   # a byte order mark, as Excel writes


def detect_delimiter(text: str) -> str:
    lines = [l for l in _text(text).splitlines()[:40] if l.strip() and not l.lower().startswith("sep=")]
    best, best_score = ",", (0, 0)
    for d in DELIMITERS:
        widths = [len(r) for r in csv.reader(lines, delimiter=d)]
        if not widths:
            continue
        common = Counter(widths).most_common(1)[0][0]
        score = (widths.count(common), common) if common >= 2 else (0, 0)
        if score > best_score:
            best, best_score = d, score
    return best


def _records(text: str, delimiter: str) -> list[tuple[int, list[str]]]:
    """(line number, cells) for every record, with Excel's 'sep=' line left out."""
    reader = csv.reader(io.StringIO(_text(text), newline=""), delimiter=delimiter)
    out = []
    for cells in reader:
        if not out and len(cells) == 1 and cells[0].lower().startswith("sep="):
            continue
        out.append((reader.line_num, cells))
    return out


def _strict_header(text: str) -> list[str] | None:
    """The header of a file in FINline's own format (comma, the seven columns by their own names), else None."""
    first = next(csv.reader(io.StringIO(_text(text), newline="")), None) or []
    return first if all(c in first for c in REQUIRED) else None


def missing_columns(text: str) -> list[str]:
    """The columns of FINline's own format that the file's first line lacks, by their exact names."""
    first = next(csv.reader(io.StringIO(_text(text), newline="")), None) or []
    return [c for c in REQUIRED if c not in first]


def _header_line(records: list[tuple[int, list[str]]]) -> int:
    """The first of the opening rows that names at least three FINline fields; else the first row."""
    for line, cells in records[:10]:
        if sum(1 for c in cells if _header_field(c)[0]) >= 3:
            return line
    return records[0][0] if records else 1


def _clean_profile(profile: dict) -> dict:
    """Check a saved profile. A profile that cannot be used raises ValueError with a plain reason."""
    if not isinstance(profile, dict):
        raise ValueError("The profile must be a JSON object.")
    if profile.get("layout") == "finline":
        return {"finline_profile": PROFILE_VERSION, "layout": "finline"}
    p = dict(profile)
    p["delimiter"] = {"tab": "\t", "\\t": "\t"}.get(p.get("delimiter", ","), p.get("delimiter", ","))
    if p["delimiter"] not in DELIMITERS:
        raise ValueError("The profile's delimiter must be a comma, semicolon, tab or pipe.")
    columns = p.get("columns")
    if not isinstance(columns, dict) or not all(isinstance(v, str) and v.strip() for v in columns.values()):
        raise ValueError('The profile needs "columns": FINline field -> your column name.')
    unknown = [f for f in columns if f not in FIELDS]
    if unknown:
        raise ValueError(f"The profile names fields FINline does not know: {', '.join(unknown)}. Use: {', '.join(FIELDS)}.")
    if p.setdefault("calendar", "gregorian") not in ("gregorian", "ethiopian"):
        raise ValueError('The profile\'s calendar must be "gregorian" or "ethiopian".')
    if p.setdefault("date_order", "dmy") not in ("dmy", "mdy"):
        raise ValueError('The profile\'s date_order must be "dmy" (31/05/2026) or "mdy" (05/31/2026).')
    if p.setdefault("decimal", ".") not in (".", ","):
        raise ValueError('The profile\'s decimal mark must be "." or ",".')
    for key, allowed in (("statuses", STATUSES), ("roles", ROLES)):
        words = p.setdefault(key, {})
        if not isinstance(words, dict):
            raise ValueError(f'The profile\'s "{key}" must map your words to FINline\'s.')
        bad = sorted({str(v) for v in words.values() if v is not None and v not in allowed})
        if bad:
            raise ValueError(f"The profile's {key} use words FINline does not know: {', '.join(bad)}. Use: {', '.join(allowed)}.")
    line = p.setdefault("header_line", 1)
    if not isinstance(line, int) or line < 1:
        raise ValueError("The profile's header_line must be a line number, 1 or more.")
    p["finline_profile"] = PROFILE_VERSION
    return p


def suggest_profile(text: str, today: date | None = None) -> dict:
    """Propose how to read this file. The institution checks it, corrects it if needed, and saves it."""
    if _strict_header(text):
        return {"finline_profile": PROFILE_VERSION, "layout": "finline"}
    delimiter = detect_delimiter(text)
    records = _records(text, delimiter)
    header_line = _header_line(records)
    header = next((cells for line, cells in records if line == header_line), [])
    body = [cells for line, cells in records if line > header_line and any(c.strip() for c in cells)]
    columns: dict[str, str] = {}
    calendars: list[str] = []
    maybe_paid = None
    for cell in header:
        found, calendar = _header_field(cell)
        if found == "?paid":
            maybe_paid = maybe_paid or (cell, calendar)
            continue
        if found and found not in columns:
            columns[found] = cell
            if calendar:
                calendars.append(calendar)
    if maybe_paid and "paid" not in columns and "due" in columns:
        columns["paid"] = maybe_paid[0]
        if maybe_paid[1]:
            calendars.append(maybe_paid[1])
    position = {c: i for i, c in enumerate(header)}

    def values(f: str, rows: list[list[str]] = body) -> list[str]:
        i = position.get(columns.get(f, ""), -1)
        return [r[i].strip() for r in rows if 0 <= i < len(r) and r[i].strip()] if i >= 0 else []

    sample = body[:EVIDENCE_ROWS]       # enough to tell the calendar, the date order and the decimal mark
    dates = [v for f in DATE_FIELDS for v in values(f, sample)]
    amounts = [v for f in NUMBER_FIELDS for v in values(f, sample)]
    profile = {"finline_profile": PROFILE_VERSION, "delimiter": delimiter, "header_line": header_line,
               "columns": columns, "calendar": _guess_calendar(dates, calendars, header, today),
               "date_order": _guess_order(dates),
               "decimal": "," if any(re.search(r"[0-9],[0-9]{1,2}$", v) for v in amounts)
               and not any(re.search(r"[0-9]\.[0-9]{1,2}$", v) for v in amounts) else ".",
               "statuses": {}, "roles": {}}
    for key, f, index in (("statuses", "status", STATUS_INDEX), ("roles", "role", ROLE_INDEX)):
        seen: dict[str, str] = {}
        for v in values(f):
            seen.setdefault(_norm(v), v)
        profile[key] = {word: index.get(n) for n, word in sorted(seen.items(), key=lambda kv: kv[1])}
    return profile


def _numeric_parts(v: str) -> list[str] | None:
    v = _TIME.sub("", _GC_MARK.sub("", _EC_MARK.sub("", v))).strip()
    parts = re.split(r"[/.\-\s]+", v)
    return parts if len(parts) == 3 and all(p.isdigit() for p in parts) else None


def _guess_order(dates: list[str]) -> str:
    day_first = month_first = 0
    for v in dates:
        parts = _numeric_parts(v)
        if parts and len(parts[0]) <= 2:
            day_first += int(parts[0]) > 13
            month_first += int(parts[1]) > 13
    return "mdy" if month_first and not day_first else "dmy"


def _guess_calendar(dates: list[str], header_calendars: list[str], header: list[str], today: date | None) -> str:
    if header_calendars:
        return Counter(header_calendars).most_common(1)[0][0]
    marked = Counter("ethiopian" if _EC_MARK.search(v) else "gregorian" for v in dates if _EC_MARK.search(v) or _GC_MARK.search(v))
    if marked:
        return marked.most_common(1)[0][0]
    order = _guess_order(dates)
    today = today or date.today()
    ethiopian_now = to_ethiopian(today)[0]
    years, votes = [], Counter()
    for v in dates:
        parts = _numeric_parts(v)
        if not parts:
            continue
        if len(parts[0]) == 4:
            y, m, d = (int(p) for p in parts)
        else:
            y = _year(parts[2]) or 0
            d, m = (int(parts[0]), int(parts[1])) if order == "dmy" else (int(parts[1]), int(parts[0]))
        years.append(y)
        ethiopian_only = m == 13 or (m == 2 and (d == 30 or (d == 29 and y % 4)))   # Pagume, or 30 Yekatit
        gregorian_only = d == 31 or y > ethiopian_now + 5     # no Ethiopian month has 31 days; a year far ahead in E.C.
        if ethiopian_only != gregorian_only:                  # a date neither calendar has is a typo, not evidence
            votes["ethiopian" if ethiopian_only else "gregorian"] += 1
    if votes:
        return "ethiopian" if votes["ethiopian"] > votes["gregorian"] else "gregorian"
    amharic = any(re.search(r"[\u1200-\u137f]", h) for h in header)   # Ge'ez script
    if amharic and years and max(years) <= to_ethiopian(today)[0] + 2 and max(years) < today.year - 4:
        return "ethiopian"                      # Amharic headers, and years that are recent only in the Ethiopian calendar
    return "gregorian"


@dataclass
class Reading:
    """What `read` found: the rows it could read, every problem with its line, and how it read the columns."""
    profile: dict
    layout: str                                   # "finline" (FINline's own format) or "other"
    rows: list[dict] = field(default_factory=list)
    problems: list[tuple[int | None, str, str]] = field(default_factory=list)   # (line, "read" or "check", text)
    mapping: list[dict] = field(default_factory=list)
    unused: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    lines: int = 0                                # data rows looked at

    @property
    def readable(self) -> bool:
        """True when every row could be read. Rows with a wrong value (a short Fayda number, a due date before
        the loan was opened) are read but named as problems."""
        return not any(kind == "read" for _, kind, _ in self.problems)

    def problem_texts(self) -> list[str]:
        return [text for _, _, text in self.problems]

    def loans(self, lender_id: str) -> dict[str, list[Loan]]:
        """The rows as loans, by Fayda number. The first row of a loan gives its amount, dates and status."""
        grouped: dict[tuple[str, str], dict] = {}
        for r in self.rows:
            entry = grouped.setdefault((r["fin"], r["loan_id"]), {**r, "instalments": []})
            entry["instalments"].append(Instalment(due=r["due"], amount=r["amount"], paid=r["paid"]))
        out: dict[str, list[Loan]] = defaultdict(list)
        for (fin, loan_id), e in grouped.items():
            out[fin].append(Loan(loan_id, lender_id, e["principal"], e["opened"],
                                 tuple(sorted(e["instalments"], key=lambda i: i.due)), balance=e["balance"],
                                 limit=e["limit"], status=e["status"], role=e["role"], group_id=e["group_id"]))
        return out


def read(text: str, profile: dict | None = None, *, max_problems: int | None = None,
         today: date | None = None) -> Reading:
    """Read a lender's file. Without a profile, one is suggested from the file. With max_problems, reading stops
    after the row that reaches it, as the file check always has."""
    profile = suggest_profile(text, today) if profile is None else _clean_profile(profile)
    if profile.get("layout") == "finline":
        return _read_finline(text, profile, max_problems)
    return _read_other(text, profile, max_problems)


def _too_many(reading: Reading, max_problems: int | None) -> bool:
    if max_problems is not None and len(reading.problems) >= max_problems:
        reading.problems.append((None, "check", "More problems may follow. Fix these first."))
        return True
    return False


def _read_finline(text: str, profile: dict, max_problems: int | None) -> Reading:
    """FINline's own format, read exactly as before this module existed."""
    out = Reading(profile=profile, layout="finline")
    reader = csv.DictReader(io.StringIO(_text(text), newline=""))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        out.problems.append((None, "read", f"Missing columns: {', '.join(missing)}"))
        return out
    out.mapping = [{"column": c, "field": c, "means": MEANS[c]} for c in reader.fieldnames if c in FIELDS]
    out.unused = [c for c in reader.fieldnames if c not in FIELDS]
    for n, raw in enumerate(reader, start=2):
        out.lines += 1
        row = {k: (v or "") for k, v in raw.items() if k is not None}
        before = len(out.problems)
        fin = row["fin"].strip()

        def problem(kind: str, text: str) -> None:
            out.problems.append((n, kind, f"Line {n}: {text}"))

        if not valid_fin(fin):
            problem("check", "the Fayda number must be 12 digits.")
        numbers = {}
        for col in ("principal", "amount"):
            try:
                numbers[col] = float(row[col])
                if numbers[col] <= 0:
                    problem("check", f"{col} must be more than zero.")
            except ValueError:
                problem("read", f"{col} is not a number.")
        for col in ("balance", "limit"):
            try:
                numbers[col] = float(row[col]) if row.get(col, "").strip() else None
            except ValueError:
                problem("read", f"{col} is not a number.")
        dates: dict[str, date | None] = {"paid": None}
        for col in DATE_FIELDS:
            value = row[col].strip()
            if col == "paid" and not value:
                continue
            try:
                dates[col] = date.fromisoformat(value)
            except ValueError:
                problem("read", f"{col} must be a date like 2026-05-31.")
        status = row.get("status", "").strip()
        if status and status not in STATUSES:
            problem("read", f"status must be one of {', '.join(STATUSES)}.")
        role = row.get("role", "").strip()
        if role and role not in ROLES:
            problem("read", f"role must be one of {', '.join(ROLES)}.")
        if "opened" in dates and "due" in dates and dates["due"] < dates["opened"]:
            problem("check", "the due date is before the loan was opened.")
        if "opened" in dates and dates["paid"] and dates["paid"] < dates["opened"]:
            problem("check", "the payment date is before the loan was opened.")
        if not any(kind == "read" for _, kind, _ in out.problems[before:]):
            out.rows.append({"line": n, "fin": fin, "loan_id": row["loan_id"].strip(), "principal": numbers["principal"],
                             "opened": dates["opened"], "due": dates["due"], "amount": numbers["amount"],
                             "paid": dates["paid"], "balance": numbers["balance"], "limit": numbers["limit"],
                             "status": status or "normal", "role": role or "borrower",
                             "group_id": row.get("group_id", "").strip() or None})
        if _too_many(out, max_problems):
            break
    if out.lines == 0:
        out.problems.append((None, "check", "The file has no rows."))
    return out


def _read_other(text: str, profile: dict, max_problems: int | None) -> Reading:
    out = Reading(profile=profile, layout="other")
    if "\ufffd" in text:                  # the replacement character: the file was not UTF-8
        out.notes.append("Some characters could not be read. In Excel, save the file as \"CSV UTF-8\".")
    records = _records(text, profile["delimiter"])
    header = next((cells for line, cells in records if line == profile["header_line"]), None)
    if header is None:
        out.problems.append((None, "read", "The file has no header row."))
        return out
    by_norm = {_norm(h): i for i, h in reversed(list(enumerate(header)))}
    position: dict[str, int] = {}
    absent = []
    for f, column in profile["columns"].items():
        if _norm(column) in by_norm:
            position[f] = by_norm[_norm(column)]
        else:
            absent.append(f"{f} ('{column}' is not in the file)")
    used = set(position.values())
    out.mapping = [{"column": header[i], "field": f, "means": MEANS[f]} for f, i in sorted(position.items(), key=lambda kv: kv[1])]
    out.unused = [h for i, h in enumerate(header) if i not in used and h.strip()]
    missing = [f for f in REQUIRED if f not in profile["columns"]] + absent
    if missing:
        out.problems.append((None, "read", f"Missing columns: {', '.join(missing)}. "
                                           "Name them in the profile, or add them to the file."))
        names = {_norm(h) for h in header}
        if names & _DPD and not {"due", "amount"} <= set(position):
            out.problems.append((None, "read", "This looks like one row per loan, with days past due. FINline needs one "
                                               "row per instalment: when each fell due, its amount, and when it was paid. "
                                               "Ask your system for the repayment schedule with payment dates."))
        if "fin" not in position and names & _CUSTOMER:
            out.problems.append((None, "read", "Your own customer number is not the Fayda number. Add a column with "
                                               "each borrower's 12-digit Fayda number."))
        if names & _MAYBE_PAID and "paid" not in position:
            out.problems.append((None, "read", "A 'payment date' column can mean the due date or the day it was paid. "
                                               "Say which in the profile."))
        return out
    out.notes.extend(_notes(profile, header))
    label = {f: f if _norm(header[i]) == _norm(f) else f"{f} ({header[i]})" for f, i in position.items()}
    unknown: dict[str, dict[str, list[int]]] = {"statuses": defaultdict(list), "roles": defaultdict(list)}
    maps = {"statuses": ({_norm(k): v for k, v in profile["statuses"].items()}, STATUS_INDEX),
            "roles": ({_norm(k): v for k, v in profile["roles"].items()}, ROLE_INDEX)}
    seen_dates: dict[str, tuple[date | None, str | None]] = {}    # loans repeat their dates and amounts on every row
    seen_numbers: dict[str, float | None] = {}

    def as_date(raw: str) -> tuple[date | None, str | None]:
        if raw not in seen_dates:
            seen_dates[raw] = parse_date(raw, profile["calendar"], profile["date_order"])
        return seen_dates[raw]

    def as_number(raw: str) -> float | None:
        if raw not in seen_numbers:
            seen_numbers[raw] = parse_number(raw, profile["decimal"])
        return seen_numbers[raw]
    for n, cells in records:
        if n <= profile["header_line"] or not any(c.strip() for c in cells):
            continue
        out.lines += 1
        before = len(out.problems)
        cell = {f: (cells[i].strip() if i < len(cells) else "") for f, i in position.items()}

        def problem(kind: str, text: str) -> None:
            out.problems.append((n, kind, f"Line {n}: {text}"))

        fin = _fin(cell["fin"])
        if not valid_fin(fin):
            hint = " Excel turned it into a short form: format the column as text before saving." if "E+" in fin.upper() else ""
            problem("check", f"the Fayda number must be 12 digits.{hint}")
        if not cell["loan_id"]:
            problem("read", f"{label['loan_id']} is empty.")
        numbers: dict[str, float | None] = {}
        for f in NUMBER_FIELDS:
            raw = cell.get(f, "")
            numbers[f] = as_number(raw) if raw else None
            if f in ("principal", "amount"):
                if numbers[f] is None:
                    problem("read", f"{label[f]} {'is empty' if not raw else repr(raw) + ' is not a number'}.")
                elif numbers[f] <= 0:
                    problem("check", f"{label[f]} must be more than zero.")
            elif raw and numbers[f] is None:
                problem("read", f"{label[f]} {raw!r} is not a number.")
        dates: dict[str, date | None] = {}
        for f in DATE_FIELDS:
            raw = cell[f]
            if f == "paid" and _norm(raw) in _NO_DATE:
                dates[f] = None
                continue
            dates[f], why = as_date(raw)
            if why == "unreadable":
                problem("read", f"{label[f]} {raw!r} is not a date FINline can read. Use a form like 31/05/2026, "
                                "2026-05-31 or 31-May-2026." if raw else f"{label[f]} is empty.")
            elif why:
                problem("read", f"{label[f]} {raw!r} is {why}.")
        words = {}
        for key, f, default in (("statuses", "status", "normal"), ("roles", "role", "borrower")):
            raw = cell.get(f, "")
            if not raw:
                words[f] = default
                continue
            mine, built_in = maps[key]
            n_raw = _norm(raw)
            words[f] = mine[n_raw] if n_raw in mine else built_in.get(n_raw)
            if words[f] is None:
                unknown[key][raw].append(n)
        if dates.get("opened") and dates.get("due") and dates["due"] < dates["opened"]:
            problem("check", "the due date is before the loan was opened.")
        if dates.get("opened") and dates.get("paid") and dates["paid"] < dates["opened"]:
            problem("check", "the payment date is before the loan was opened.")
        if not any(kind == "read" for _, kind, _ in out.problems[before:]) and words["status"] and words["role"]:
            out.rows.append({"line": n, "fin": fin, "loan_id": cell["loan_id"], "principal": numbers["principal"],
                             "opened": dates["opened"], "due": dates["due"], "amount": numbers["amount"],
                             "paid": dates["paid"], "balance": numbers["balance"], "limit": numbers["limit"],
                             "status": words["status"], "role": words["role"], "group_id": cell.get("group_id") or None})
        if _too_many(out, max_problems):
            break
    for key, f, allowed in (("statuses", "status", STATUSES), ("roles", "role", ROLES)):
        for raw, lines in unknown[key].items():
            why = AMBIGUOUS_STATUS.get(_norm(raw), "") if f == "status" else ""
            more = f" (and {len(lines) - 1} more lines)" if len(lines) > 1 else ""
            out.problems.append((lines[0], "read", f"Line {lines[0]}: {f} {raw!r} is not known{more}. In the profile, say "
                                                   f"which of {', '.join(allowed)} it means. {why}".rstrip()))
    if out.lines == 0:
        out.problems.append((None, "check", "The file has no rows."))
    return out


def _notes(profile: dict, header: list[str]) -> list[str]:
    notes = []
    if profile["calendar"] == "ethiopian":
        notes.append("Dates are read in the Ethiopian calendar; dates marked G.C. as Gregorian. Check the first rows: "
                     "each date is shown in both calendars. If they are wrong, set \"calendar\" to \"gregorian\" in the profile.")
    else:
        notes.append("Dates are read in the Gregorian calendar; dates marked E.C. or ዓ.ም as Ethiopian. Check the first "
                     "rows: each date is shown in both calendars. If they are wrong, set \"calendar\" to \"ethiopian\" "
                     "in the profile.")
    notes.append("Dates like 05/06/2018 are read " + ("day first: day 5 of month 6." if profile["date_order"] == "dmy"
                                                       else "month first: month 5, day 6."))
    lateness = sorted(w for w, s in profile["statuses"].items() if s == "normal" and _norm(w) in _LATENESS)
    if lateness:
        notes.append(f"Read as normal: {', '.join(lateness)}. FINline takes lateness from the payment dates.")
    return notes


def report(reading: Reading, *, preview: int = 0, limit: int | None = MAX_PROBLEMS) -> dict:
    """What a person checking the file sees: whether it passed, how each column was read, every problem with
    its line, the profile to save, and the first rows as FINline reads them (Fayda numbers shown masked)."""
    problems = reading.problem_texts()
    shown = problems if limit is None or len(problems) <= limit else problems[:limit] + [
        f"{len(problems) - limit} more problems are not shown. Fix these first."]
    out = {"passed": not problems, "rows": reading.lines, "problems": shown, "problem_count": len(problems),
           "layout": reading.layout, "mapping": reading.mapping,
           "mapping_text": [f"{m['column']} → {m['field']}" for m in reading.mapping],
           "unused": reading.unused, "notes": reading.notes, "profile": reading.profile,
           "loans": len({(r["fin"], r["loan_id"]) for r in reading.rows}),
           "people": len({r["fin"] for r in reading.rows})}
    if preview:
        out["preview"] = [preview_row(r) for r in reading.rows[:preview]]
    return out


def _both_calendars(d: date | None) -> dict | None:
    if d is None:
        return None
    y, m, day = to_ethiopian(d)
    return {"gregorian": d.isoformat(), "ethiopian": f"{MONTHS_EN[m - 1]} {day}, {y} E.C."}


def preview_row(r: dict) -> dict:
    """One row as FINline reads it, for a person to check: the Fayda number masked, each date in both calendars."""
    fin = r["fin"]
    return {"line": r["line"], "fin": ("•" * 8 + fin[-4:]) if len(fin) >= 4 else "•" * len(fin),
            "loan_id": r["loan_id"], "principal": r["principal"], "opened": _both_calendars(r["opened"]),
            "due": _both_calendars(r["due"]), "amount": r["amount"], "paid": _both_calendars(r["paid"]),
            "balance": r["balance"], "limit": r["limit"], "status": r["status"], "role": r["role"], "group_id": r["group_id"]}


def load_profile(path_or_profile) -> dict | None:
    """A profile from a JSON file path, or one given as a dict. None stays None."""
    if path_or_profile is None or isinstance(path_or_profile, dict):
        return path_or_profile
    from pathlib import Path
    return json.loads(Path(path_or_profile).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Run in the lender's own building: the file is read here and goes nowhere."""
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser(description="Check how FINline reads your loan file. The file stays on this machine.")
    p.add_argument("action", choices=("suggest", "check"))
    p.add_argument("file")
    p.add_argument("--profile")
    p.add_argument("--rows", type=int, default=5, help="rows to show as FINline reads them")
    a = p.parse_args(argv)
    text = Path(a.file).read_text(encoding="utf-8-sig", errors="replace")
    if a.action == "suggest":
        print(json.dumps(suggest_profile(text), indent=1, ensure_ascii=False))
        return 0
    out = report(read(text, load_profile(a.profile)), preview=a.rows, limit=None)
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
