"""Fit a scorecard on real past loans and write it to a small JSON file.

    python -m faydascore.train <folder with the lender's files> <output.json> [--name NAME]

Needs numpy and scikit-learn (only for fitting; the service itself does not). The report it
prints is honest by construction: accuracy is measured on loans the model did not see
(five-fold cross-validation), never on the loans it learned from.
"""
from __future__ import annotations

import argparse
import json
from datetime import date


def fit(cases, name: str, source: str) -> dict:
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from .score import FEATURES, PointsTable, facts, feature_vector

    rows = []
    for c in cases:
        f = facts(list(c.loans), c.as_of)
        if f["instalments_due"] >= 1:
            rows.append((feature_vector(f), c))
    X = np.array([x for x, _ in rows])
    y = np.array([int(c.repaid) for _, c in rows])

    pipe = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
    held_out = cross_val_predict(pipe, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=0),
                                 method="predict_proba")[:, 1]
    q33, q66 = np.quantile(held_out, [1 / 3, 2 / 3])
    thirds = {
        "top": float(y[held_out >= q66].mean()),
        "middle": float(y[(held_out < q66) & (held_out >= q33)].mean()),
        "bottom": float(y[held_out < q33].mean()),
    }

    v1 = PointsTable()
    v1_scored = [(r.score, int(c.repaid)) for r, c in ((v1.score(list(c.loans), c.as_of), c) for _, c in rows) if r.usable]
    thin = np.array([facts(list(c.loans), c.as_of)["instalments_due"] < v1.min_due_instalments for _, c in rows])

    pipe.fit(X, y)
    scaler, lr = pipe[0], pipe[-1]
    return {
        "name": name,
        "features": list(FEATURES),
        "mean": [float(v) for v in scaler.mean_],
        "std": [float(v) for v in scaler.scale_],
        "coef": [float(v) for v in lr.coef_[0]],
        "intercept": float(lr.intercept_[0]),
        "bands": {"strong": int(round(100 * q66)), "fair": int(round(100 * q33))},
        "report": {
            "fitted_on": date.today().isoformat(),
            "source": source,
            "people_in_file": len(cases),
            "people_scored": len(rows),
            "repaid_share": round(float(y.mean()), 4),
            "auc_held_out": round(float(roc_auc_score(y, held_out)), 4),
            "auc_held_out_thin_files": round(float(roc_auc_score(y[thin], held_out[thin])), 4) if thin.any() else None,
            "thin_files": int(thin.sum()),
            "repaid_share_by_third": {k: round(v, 4) for k, v in thirds.items()},
            "points_table_v1": {
                "people_scored": len(v1_scored),
                "auc": round(float(roc_auc_score([o for _, o in v1_scored], [s for s, _ in v1_scored])), 4),
            },
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--name", default="scorecard-v2")
    ap.add_argument("--source", default="SuperLender public dataset (Nigeria, 2016-2017)")
    args = ap.parse_args()

    from .adapters.superlender import load

    spec = fit(load(args.folder), args.name, args.source)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1)
    r = spec["report"]
    print(f"Source: {r['source']}")
    print(f"People: {r['people_in_file']}   scored: {r['people_scored']}   repaid: {r['repaid_share']:.1%}")
    print(f"Fitted scorecard, on loans it did not see: AUC {r['auc_held_out']}"
          f"   (thin files, {r['thin_files']} people: {r['auc_held_out_thin_files']})")
    print(f"Points table v1, same data: AUC {r['points_table_v1']['auc']} on {r['points_table_v1']['people_scored']} people")
    t = r["repaid_share_by_third"]
    print(f"Repaid, by third of score: top {t['top']:.1%}   middle {t['middle']:.1%}   bottom {t['bottom']:.1%}")
    print(f"Written to {args.out}")


if __name__ == "__main__":
    main()
