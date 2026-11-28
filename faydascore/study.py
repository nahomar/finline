"""Large-data study: how well do the score models, a gradient-boosted model and the fraud and
anomaly signals work on a real file of several hundred thousand applicants?

    python -m faydascore.study <folder with the Home Credit files> <report.json>

Everything is measured on people the model did not learn from (five-fold cross-validation).
Needs pandas, pyarrow, numpy and scikit-learn (see requirements-train.txt).
"""
from __future__ import annotations

import json
import sys
import time


def run(folder: str) -> dict:
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from .adapters.homecredit import BASE, EXTRA, build
    from .monitor import psi
    from .score import LOGGED

    t0 = time.time()
    t = build(folder)
    build_seconds = time.time() - t0
    y = t["repaid"].to_numpy().astype(int)
    cv = StratifiedKFold(5, shuffle=True, random_state=0)

    def logged(cols):
        x = t[cols].to_numpy(dtype=float).copy()
        for i, c in enumerate(cols):
            if c in LOGGED or c in ("debt_now", "overdue_amount_now", "max_overdue_amount_ever", "avg_loan_size",
                                    "current_overdue_days", "days_since_newest_loan", "payments_due", "months_of_history"):
                x[:, i] = np.log1p(np.clip(x[:, i], 0, None))
        return x

    def held_out(model, x):
        return cross_val_predict(model, x, y, cv=cv, method="predict_proba")[:, 1]

    scorecard = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    p_card = held_out(scorecard, logged(BASE))
    boosted = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
                                             l2_regularization=1.0, random_state=0)
    p_boost_base = held_out(boosted, t[BASE].to_numpy(dtype=float))
    p_boost = held_out(boosted, t[BASE + EXTRA].to_numpy(dtype=float))

    def by_tenth(p):
        edges = np.quantile(p, np.linspace(0, 1, 11))
        idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, 9)
        return [round(float(1 - y[idx == k].mean()), 4) for k in range(10)]   # default rate, worst tenth first

    # ---- fraud and anomaly signals: do flagged people default more? ---------------------
    base_default = float(1 - y.mean())

    def flag(mask) -> dict:
        n = int(mask.sum())
        rate = float(1 - y[mask].mean()) if n else None
        return {"people": n, "share": round(n / len(y), 4), "default_rate": round(rate, 4) if n else None,
                "times_the_average": round(rate / base_default, 2) if n else None}

    stack = flag((t["opened_last_90d"] >= 3).to_numpy())
    burst = flag((t["opened_last_180d"] >= 5).to_numpy())
    jump = flag(((t["newest_to_avg_size"] >= 3) & (t["loans_total"] >= 3)).to_numpy())
    overdue_now = flag((t["current_overdue_days"] > 0).to_numpy())

    pattern = ["opened_last_90d", "opened_last_180d", "opened_last_365d", "days_since_newest_loan",
               "newest_to_avg_size", "debt_to_credit", "loans_open_now", "times_extended", "kinds_of_credit"]
    iso = IsolationForest(n_estimators=200, contamination="auto", random_state=0, n_jobs=-1)
    xa = t[pattern].to_numpy(dtype=float)
    iso.fit(xa)
    oddness = -iso.score_samples(xa)                     # higher = more unusual; never sees who defaulted
    top1 = flag(oddness >= np.quantile(oddness, 0.99))
    top5 = flag(oddness >= np.quantile(oddness, 0.95))

    # does the anomaly score add anything the boosted model lacks?
    x_plus = np.column_stack([t[BASE + EXTRA].to_numpy(dtype=float), oddness])
    p_boost_plus = held_out(boosted, x_plus)

    # ---- stability: would the score distribution alarm falsely on a random half? --------
    half = np.random.default_rng(0).random(len(y)) < 0.5
    stability = psi(p_boost[half], p_boost[~half])

    return {
        "source": "Home Credit Default Risk (public competition data, 2018)",
        "people_in_file": 307511,
        "people_with_history_at_other_lenders": int(len(t)),
        "earlier_loans": 1716428,
        "monthly_repayment_records": 27299925,
        "default_rate": round(base_default, 4),
        "seconds_to_build_facts_for_everyone": round(build_seconds, 1),
        "auc": {
            "scorecard_7_facts": round(float(roc_auc_score(y, p_card)), 4),
            "boosted_7_facts": round(float(roc_auc_score(y, p_boost_base)), 4),
            "boosted_28_facts": round(float(roc_auc_score(y, p_boost)), 4),
            "boosted_28_facts_plus_anomaly_score": round(float(roc_auc_score(y, p_boost_plus)), 4),
        },
        "default_rate_by_tenth_worst_first": {"scorecard": by_tenth(p_card), "boosted": by_tenth(p_boost)},
        "signals": {
            "three_or_more_loans_opened_in_90_days": stack,
            "five_or_more_loans_opened_in_180_days": burst,
            "newest_loan_three_times_usual_size": jump,
            "something_overdue_right_now": overdue_now,
            "anomaly_score_top_1_percent": top1,
            "anomaly_score_top_5_percent": top5,
        },
        "score_stability_psi_random_halves": round(float(stability), 5),
    }


if __name__ == "__main__":
    report = run(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1))
