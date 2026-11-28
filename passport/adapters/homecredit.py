"""Adapter for the public Home Credit dataset: 307,511 loan applicants, 1.7 million earlier
loans at OTHER lenders as reported to a credit bureau, and 27.3 million monthly repayment
status records. Published by Home Credit Group for a 2018 competition.

This is the closest public match to what the passport does: judging a new applicant from
their repayment history at other lenders. The files are not shipped with this project.

Working at this size, the facts are computed for everyone at once with pandas instead of
one Python object per loan. The definitions are the same as passport.score.facts.

Monthly status codes: 0 = paid on time, 1 = up to 30 days late, 2 = 31-60, 3 = 61-90,
4 = 91-120, 5 = over 120 days or written off, C = closed, X = unknown.
"""
from __future__ import annotations

from pathlib import Path

DELAY_DAYS = {"0": 0, "1": 15, "2": 45, "3": 75, "4": 105, "5": 150}

BASE = ["loans_repaid", "on_time_share", "longest_delay_days", "last_loan_delay_days",
        "recent_avg_delay_days", "days_since_last_activity", "largest_loan_repaid"]

EXTRA = ["loans_open_now", "loans_total", "payments_due", "months_of_history", "late_share_last_6m",
         "late_share_last_12m", "late_share_before_12m", "opened_last_90d", "opened_last_180d",
         "opened_last_365d", "days_since_newest_loan", "debt_now", "debt_to_credit", "overdue_amount_now",
         "current_overdue_days", "max_overdue_amount_ever", "times_extended", "kinds_of_credit",
         "avg_loan_size", "newest_to_avg_size", "unknown_status_share"]


def build(folder: str | Path):
    """Returns a table with one row per applicant: id, repaid (True/False), and the facts."""
    import numpy as np
    import pandas as pd

    folder = Path(folder)
    app = pd.read_parquet(folder / "app_train.parquet", columns=["SK_ID_CURR", "TARGET"])
    b = pd.read_parquet(folder / "bureau.parquet")
    bb = pd.read_parquet(folder / "bureau_balance.parquet")
    b = b[b["SK_ID_CURR"].isin(app["SK_ID_CURR"])].copy()

    # ---- per-loan summary of the monthly records -------------------------------------
    bb = bb[bb["SK_ID_BUREAU"].isin(b["SK_ID_BUREAU"])]
    known = bb[bb["STATUS"].isin(list(DELAY_DAYS))].copy()
    known["delay"] = known["STATUS"].map(DELAY_DAYS).astype("int16")
    known["late"] = (known["delay"] > 0).astype("int8")
    m = known["MONTHS_BALANCE"]
    known["late_6"], known["due_6"] = known["late"] * (m >= -6), (m >= -6).astype("int8")
    known["late_12"], known["due_12"] = known["late"] * (m >= -12), (m >= -12).astype("int8")
    per_loan = known.groupby("SK_ID_BUREAU").agg(
        due=("late", "size"), late=("late", "sum"), worst=("delay", "max"),
        late_6=("late_6", "sum"), due_6=("due_6", "sum"), late_12=("late_12", "sum"), due_12=("due_12", "sum"))
    span = bb.groupby("SK_ID_BUREAU").agg(months=("MONTHS_BALANCE", "size"),
                                          unknown=("STATUS", lambda s: (s == "X").sum()))
    b = b.join(per_loan, on="SK_ID_BUREAU").join(span, on="SK_ID_BUREAU")

    # Loans with no monthly records: count one payment, late if the bureau shows any overdue.
    no_monthly = b["due"].isna()
    summary_late = ((b["CREDIT_DAY_OVERDUE"] > 0) | (b["AMT_CREDIT_MAX_OVERDUE"].fillna(0) > 0)).astype(int)
    b.loc[no_monthly, "due"] = 1
    b.loc[no_monthly, "late"] = summary_late[no_monthly]
    b.loc[no_monthly, "worst"] = np.where(summary_late[no_monthly] == 1, 15, 0)
    for c in ("late_6", "due_6", "late_12", "due_12", "months", "unknown"):
        b[c] = b[c].fillna(0)
    b["worst"] = np.maximum(b["worst"], b["CREDIT_DAY_OVERDUE"].clip(upper=3650))

    b["closed"] = (b["CREDIT_ACTIVE"] == "Closed").astype(int)
    b["open"] = (b["CREDIT_ACTIVE"] == "Active").astype(int)
    b["age_days"] = -b["DAYS_CREDIT"]
    last_seen = np.where(b["closed"] == 1, -b["DAYS_ENDDATE_FACT"], -b["DAYS_CREDIT_UPDATE"])
    b["since_activity"] = pd.Series(last_seen, index=b.index).fillna(b["age_days"]).clip(lower=0)
    b["repaid_amount"] = b["AMT_CREDIT_SUM"].where(b["closed"] == 1, 0).fillna(0)
    b["debt"] = b["AMT_CREDIT_SUM_DEBT"].fillna(0).clip(lower=0) * b["open"]
    b["open_credit"] = b["AMT_CREDIT_SUM"].fillna(0) * b["open"]
    for days in (90, 180, 365):
        b[f"new_{days}"] = (b["age_days"] <= days).astype(int)

    # ---- most recent loans ------------------------------------------------------------
    b = b.sort_values(["SK_ID_CURR", "age_days"])
    b["rank"] = b.groupby("SK_ID_CURR").cumcount()
    newest = b[b["rank"] == 0].set_index("SK_ID_CURR")
    recent3 = b[b["rank"] < 3].groupby("SK_ID_CURR")["worst"].mean()

    g = b.groupby("SK_ID_CURR")
    t = pd.DataFrame({
        "loans_repaid": g["closed"].sum(),
        "loans_open_now": g["open"].sum(),
        "loans_total": g.size(),
        "payments_due": g["due"].sum(),
        "payments_late": g["late"].sum(),
        "longest_delay_days": g["worst"].max(),
        "days_since_last_activity": g["since_activity"].min(),
        "largest_loan_repaid": g["repaid_amount"].max(),
        "months_of_history": g["months"].sum(),
        "late_6": g["late_6"].sum(), "due_6": g["due_6"].sum(),
        "late_12": g["late_12"].sum(), "due_12": g["due_12"].sum(),
        "opened_last_90d": g["new_90"].sum(), "opened_last_180d": g["new_180"].sum(),
        "opened_last_365d": g["new_365"].sum(),
        "debt_now": g["debt"].sum(), "open_credit": g["open_credit"].sum(),
        "overdue_amount_now": g["AMT_CREDIT_SUM_OVERDUE"].sum(),
        "current_overdue_days": g["CREDIT_DAY_OVERDUE"].max(),
        "max_overdue_amount_ever": g["AMT_CREDIT_MAX_OVERDUE"].max().fillna(0),
        "times_extended": g["CNT_CREDIT_PROLONG"].sum(),
        "kinds_of_credit": g["CREDIT_TYPE"].nunique(),
        "avg_loan_size": g["AMT_CREDIT_SUM"].mean().fillna(0),
        "unknown": g["unknown"].sum(),
    })
    t["on_time_share"] = 1 - t["payments_late"] / t["payments_due"]
    t["last_loan_delay_days"] = newest["worst"]
    t["recent_avg_delay_days"] = recent3
    t["days_since_newest_loan"] = newest["age_days"]
    t["late_share_last_6m"] = (t["late_6"] / t["due_6"]).fillna(0)
    t["late_share_last_12m"] = (t["late_12"] / t["due_12"]).fillna(0)
    older_due = (t["payments_due"] - t["due_12"]).clip(lower=0)
    t["late_share_before_12m"] = ((t["payments_late"] - t["late_12"]).clip(lower=0) / older_due).fillna(0)
    t["debt_to_credit"] = (t["debt_now"] / t["open_credit"]).replace([np.inf, -np.inf], 0).fillna(0).clip(upper=5)
    t["newest_to_avg_size"] = (newest["AMT_CREDIT_SUM"].fillna(0) / t["avg_loan_size"]).replace(
        [np.inf, -np.inf], 0).fillna(0).clip(upper=50)
    t["unknown_status_share"] = (t["unknown"] / t["months_of_history"]).fillna(0)

    out = app.set_index("SK_ID_CURR").join(t[BASE + EXTRA], how="inner")
    out["repaid"] = out.pop("TARGET") == 0
    return out.reset_index()
