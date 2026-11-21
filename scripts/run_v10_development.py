"""V10 development estimate (pre-registered in research/ai-temporal-v10-preregistration.md).

Uses only already-opened labels. Every number written here is a DEVELOPMENT
estimate, never a final or independent result.

Usage:  python scripts/run_v10_development.py [--quick]
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from variant_time_machine.ai_temporal_v8 import (  # noqa: E402
    V8_FEATURE_NAMES,
    _load_development,
)
from variant_time_machine.v10_features import (  # noqa: E402
    CONSEQUENCE_DETAIL_FEATURES,
    CONSTRAINT_FEATURES,
    GENE_FEATURES,
    RESIDUE_FEATURES,
    V10_NEW_FEATURE_NAMES,
    GeneConstraint,
    SnapshotEvidence,
    load_snapshot_rows,
    v10_new_features,
)

SEED = 20260810
HISTORY_DB = ROOT / "data/processed/clinvar_history.sqlite3"
GNOMAD = ROOT / "data/raw/gnomad/gnomad.v2.1.1.lof_metrics.by_gene.txt.bgz"
OUT = ROOT / "outputs/v10/development"
ALL_FEATURES = tuple(V8_FEATURE_NAMES) + V10_NEW_FEATURE_NAMES


def candidates(quick: bool) -> list[tuple[str, int, object]]:
    """(name, simplicity rank, estimator); lower rank = simpler."""
    trees = 150 if quick else 500
    specs: list[tuple[str, int, object]] = [
        (
            f"logistic_C_{c}",
            0,
            make_pipeline(
                StandardScaler(),
                LogisticRegression(C=c, class_weight="balanced", max_iter=5000),
            ),
        )
        for c in (0.1, 1.0)
    ]
    specs += [
        (
            f"hgb_lr_{lr}_depth_{depth}",
            1,
            HistGradientBoostingClassifier(
                learning_rate=lr,
                max_depth=depth,
                max_iter=300,
                class_weight="balanced",
                random_state=SEED,
            ),
        )
        for lr in (0.05, 0.1)
        for depth in (3, 6)
    ]
    specs.append(
        (
            "extra_trees_v9_1_config",
            2,
            ExtraTreesClassifier(
                n_estimators=trees,
                max_depth=None,
                min_samples_leaf=5,
                class_weight="balanced",
                random_state=SEED,
                n_jobs=-1,
            ),
        )
    )
    return specs


def fit(model, x, y, w):
    from sklearn.base import clone

    model = clone(model)
    if hasattr(model, "steps"):
        model.fit(x, y, **{f"{model.steps[-1][0]}__sample_weight": w})
    else:
        model.fit(x, y, sample_weight=w)
    return model


def weighted_ba(y, pred, w) -> float:
    pos, neg = y == 1, y == 0
    tpr = w[pos & (pred == 1)].sum() / w[pos].sum()
    tnr = w[neg & (pred == 0)].sum() / w[neg].sum()
    return float((tpr + tnr) / 2)


def best_threshold(y, prob, w) -> tuple[float, float]:
    grid = np.round(np.arange(0.02, 0.981, 0.01), 2)
    scores = [weighted_ba(y, (prob >= t).astype(int), w) for t in grid]
    index = int(np.argmax(scores))
    return float(grid[index]), float(scores[index])


def inner_oof(model, x, y, w, groups, folds=5):
    prob = np.zeros(len(y))
    for train, test in GroupKFold(n_splits=folds).split(x, y, groups):
        fitted = fit(model, x[train], y[train], w[train])
        prob[test] = fitted.predict_proba(x[test])[:, 1]
    return prob


def select(x, y, w, groups, specs):
    """Pick a candidate by grouped inner CV; return (name, model, threshold, table)."""
    rows = []
    for name, rank, model in specs:
        prob = inner_oof(model, x, y, w, groups)
        threshold, score = best_threshold(y, prob, w)
        rows.append({"candidate": name, "rank": rank, "weighted_ba": score, "threshold": threshold})
    top = max(row["weighted_ba"] for row in rows)
    eligible = [row for row in rows if row["weighted_ba"] >= top - 0.005]
    chosen = min(eligible, key=lambda row: (row["rank"], -row["weighted_ba"]))
    model = dict((name, model) for name, _, model in specs)[chosen["candidate"]]
    return chosen["candidate"], model, chosen["threshold"], rows


def metrics(y, pred, prob=None) -> dict:
    tp = int(((y == 1) & (pred == 1)).sum())
    tn = int(((y == 0) & (pred == 0)).sum())
    fp = int(((y == 0) & (pred == 1)).sum())
    fn = int(((y == 1) & (pred == 0)).sum())
    out = {
        "n": int(len(y)),
        "accuracy": (tp + tn) / len(y),
        "balanced_accuracy": (tp / max(tp + fn, 1) + tn / max(tn + fp, 1)) / 2,
        "pathogenic_recall": tp / max(tp + fn, 1),
        "benign_recall": tn / max(tn + fp, 1),
        "TN": tn, "FP": fp, "FN": fn, "TP": tp,
    }  # fmt: skip
    if prob is not None and len(set(y.tolist())) == 2:
        out["roc_auc"] = float(roc_auc_score(y, prob))
    return out


def ba(y, pred) -> float:
    pos, neg = y == 1, y == 0
    return ((pred[pos] == 1).mean() + (pred[neg] == 0).mean()) / 2


def paired_bootstrap(y, a, b, components, reps=10_000) -> list[float]:
    rng = np.random.default_rng(SEED)
    unique = np.unique(components)
    members = {c: np.flatnonzero(components == c) for c in unique}
    diffs = []
    for _ in range(reps):
        pick = rng.choice(unique, size=len(unique), replace=True)
        index = np.concatenate([members[c] for c in pick])
        yy = y[index]
        if yy.min() == yy.max():
            continue
        diffs.append(ba(yy, a[index]) - ba(yy, b[index]))
    return [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]


def raw_rows(ids_by_role: dict[str, list[str]]) -> dict[str, dict]:
    rows = {}
    with sqlite3.connect(f"file:{HISTORY_DB}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        for role, ids in ids_by_role.items():
            for start in range(0, len(ids), 500):
                chunk = ids[start : start + 500]
                marks = ",".join("?" for _ in chunk)
                query = (
                    "SELECT variation_id, names, gene_symbols FROM variant_release "
                    f"WHERE release_role=? AND variation_id IN ({marks})"
                )
                for row in connection.execute(query, (role, *chunk)):
                    rows[(role, str(row["variation_id"]))] = dict(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="fewer trees, for a smoke test")
    args = parser.parse_args()
    started = time.time()
    OUT.mkdir(parents=True, exist_ok=True)

    print("Loading V8 development set ...", flush=True)
    base_records, base_x, base_y, base_groups, _ = _load_development(
        ROOT / "data/processed/resolved_direction_v2.sqlite3",
        HISTORY_DB,
        ROOT / "outputs/ai_temporal_v7/temporal_test_predictions.csv",
    )
    assert len(base_y) == 9818

    opened = list(csv.DictReader(open(ROOT / "data/processed/v9_1/v9_1_all_eligible_dataset.csv", encoding="utf-8")))
    opened_x = np.asarray([[float(r[f"feature__{n}"]) for n in V8_FEATURE_NAMES] for r in opened])
    opened_y = np.asarray([int(r["dataset_outcome"] == "moved_toward_pathogenic") for r in opened])
    opened_ids = [r["variation_id"] for r in opened]
    opened_comp = np.asarray([r["component_hash"] for r in opened])
    folds = {r["variation_id"]: int(r["outer_fold"]) for r in csv.DictReader(open(ROOT / "outputs/v9_exploratory/fold_assignments.csv", encoding="utf-8"))}
    opened_fold = np.asarray([folds[i] for i in opened_ids])

    # Raw names / genes for every row, from each row's own predictor snapshot.
    role = {"older": "older", "newer": "newer"}
    ids_by_role = {"older": [], "newer": opened_ids.copy()}
    for record in base_records:
        ids_by_role[role[record["development_era"]]].append(record["variation_id"])
    rows = raw_rows(ids_by_role)

    print("Building snapshot evidence (Jan 2022, Jan 2024) ...", flush=True)
    constraint = GeneConstraint(GNOMAD)
    evidence = {r: SnapshotEvidence(load_snapshot_rows(HISTORY_DB, r)) for r in ("older", "newer")}

    def new_features(era: str, variation_id: str):
        return v10_new_features(rows[(era, variation_id)], evidence[era], constraint)

    base_new = np.asarray([new_features(r["development_era"], r["variation_id"]) for r in base_records])
    opened_new = np.asarray([new_features("newer", i) for i in opened_ids])
    x_base = np.hstack([base_x, base_new])
    x_open = np.hstack([opened_x, opened_new])
    print(f"Features ready in {time.time() - started:.0f}s: {x_base.shape[1]} columns", flush=True)

    groups_base = np.asarray([f"base:{g}" for g in base_groups])
    groups_open = np.asarray([f"opened:{c}" for c in opened_comp])

    def weights(groups):
        values, counts = np.unique(groups, return_counts=True)
        size = dict(zip(values, counts))
        return np.asarray([1 / size[g] for g in groups])

    specs = candidates(args.quick)
    feature_index = {name: i for i, name in enumerate(ALL_FEATURES)}

    def columns(names):
        return [feature_index[n] for n in names]

    ablation_sets = {
        "v8_only": columns(V8_FEATURE_NAMES),
        "plus_consequence_detail": columns(tuple(V8_FEATURE_NAMES) + CONSEQUENCE_DETAIL_FEATURES),
        "plus_residue": columns(tuple(V8_FEATURE_NAMES) + CONSEQUENCE_DETAIL_FEATURES + RESIDUE_FEATURES),
        "plus_gene": columns(tuple(V8_FEATURE_NAMES) + CONSEQUENCE_DETAIL_FEATURES + RESIDUE_FEATURES + GENE_FEATURES),
        "all_v10": columns(ALL_FEATURES),
    }
    assert ablation_sets["all_v10"] == list(range(len(ALL_FEATURES)))
    _ = CONSTRAINT_FEATURES

    oof_prob = np.zeros(len(opened_y))
    oof_pred = np.zeros(len(opened_y), dtype=int)
    # Fair baseline (audit 2026-11-21): V8's 64 features through V10's exact design.
    v8_design_prob = np.zeros(len(opened_y))
    v8_design_pred = np.zeros(len(opened_y), dtype=int)
    v8_cols = ablation_sets["v8_only"]
    selections = []
    ablation_pred = {k: np.zeros(len(opened_y), dtype=int) for k in ablation_sets}
    ablation_prob = {k: np.zeros(len(opened_y)) for k in ablation_sets}
    et_spec = [s for s in specs if s[0] == "extra_trees_v9_1_config"]

    for k in sorted(set(opened_fold.tolist())):
        test = opened_fold == k
        x_train = np.vstack([x_base, x_open[~test]])
        y_train = np.concatenate([base_y, opened_y[~test]])
        g_train = np.concatenate([groups_base, groups_open[~test]])
        w_train = weights(g_train)
        name, model, threshold, table = select(x_train, y_train, w_train, g_train, specs)
        fitted = fit(model, x_train, y_train, w_train)
        prob = fitted.predict_proba(x_open[test])[:, 1]
        oof_prob[test], oof_pred[test] = prob, (prob >= threshold).astype(int)
        selections.append({"outer_fold": k, "selected": name, "threshold": threshold, "candidates": table})
        print(f"  fold {k}: {name} @ {threshold:.2f} ({time.time() - started:.0f}s)", flush=True)
        _, b_model, b_threshold, _ = select(x_train[:, v8_cols], y_train, w_train, g_train, specs)
        b_fit = fit(b_model, x_train[:, v8_cols], y_train, w_train)
        p = b_fit.predict_proba(x_open[test][:, v8_cols])[:, 1]
        v8_design_prob[test], v8_design_pred[test] = p, (p >= b_threshold).astype(int)
        for set_name, cols in ablation_sets.items():
            _, et_model, et_threshold, _ = select(x_train[:, cols], y_train, w_train, g_train, et_spec)
            et_fit = fit(et_model, x_train[:, cols], y_train, w_train)
            p = et_fit.predict_proba(x_open[test][:, cols])[:, 1]
            ablation_prob[set_name][test], ablation_pred[set_name][test] = p, (p >= et_threshold).astype(int)

    # Comparisons on the same 1,000 opened rows.
    v8 = {r["variation_id"]: r for r in csv.DictReader(open(ROOT / "outputs/ai_temporal_v8/temporal_test_predictions.csv", encoding="utf-8"))}
    v91 = {r["variation_id"]: r for r in csv.DictReader(open(ROOT / "outputs/v9_1_development/oof_predictions.csv", encoding="utf-8"))}
    v8_pred = np.asarray([int(v8[i]["v8_prediction"] == "pathogenic") for i in opened_ids])
    v8_prob = np.asarray([float(v8[i]["v8_probability"]) for i in opened_ids])
    v91_pred = np.asarray([int(v91[i]["v9_1_prediction"] == "moved_toward_pathogenic") for i in opened_ids])
    v91_prob = np.asarray([float(v91[i]["v9_1_probability"]) for i in opened_ids])
    missense = np.asarray([v8[i]["consequence"] == "missense" for i in opened_ids])

    def block(mask):
        y = opened_y[mask]
        return {
            "V8_sealed": metrics(y, v8_pred[mask], v8_prob[mask]),
            "V9_1_nested_oof": metrics(y, v91_pred[mask], v91_prob[mask]),
            "V8_features_same_design": metrics(y, v8_design_pred[mask], v8_design_prob[mask]),
            "V10_nested_oof": metrics(y, oof_pred[mask], oof_prob[mask]),
        }

    everything = np.ones(len(opened_y), dtype=bool)
    report = {
        "status": "DEVELOPMENT ESTIMATE on 1,000 already-opened rows. Not a final or independent result.",
        "quick_mode": args.quick,
        "feature_count": len(ALL_FEATURES),
        "all_rows": block(everything),
        "missense_rows": block(missense),
        "paired_ba_intervals_95": {
            "V10_minus_V8_all": paired_bootstrap(opened_y, oof_pred, v8_pred, opened_comp),
            "V10_minus_V9_1_all": paired_bootstrap(opened_y, oof_pred, v91_pred, opened_comp),
            "V10_minus_V8_missense": paired_bootstrap(opened_y[missense], oof_pred[missense], v8_pred[missense], opened_comp[missense]),
            "V10_minus_V8_features_same_design_all": paired_bootstrap(opened_y, oof_pred, v8_design_pred, opened_comp),
            "V10_minus_V8_features_same_design_missense": paired_bootstrap(opened_y[missense], oof_pred[missense], v8_design_pred[missense], opened_comp[missense]),
        },
        "ablation_extra_trees": {
            name: {"all": metrics(opened_y, ablation_pred[name], ablation_prob[name]),
                   "missense": metrics(opened_y[missense], ablation_pred[name][missense], ablation_prob[name][missense])}
            for name in ablation_sets
        },  # fmt: skip
        "outer_fold_selections": selections,
        "runtime_seconds": round(time.time() - started),
    }
    suffix = "_quick" if args.quick else ""
    (OUT / f"v10_development_report{suffix}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (OUT / f"v10_oof_predictions{suffix}.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["variation_id", "component_hash", "actual_pathogenic", "v10_probability", "v10_prediction", "v8_prediction", "v9_1_prediction", "missense"])
        for i, vid in enumerate(opened_ids):
            writer.writerow([vid, opened_comp[i], opened_y[i], f"{oof_prob[i]:.6f}", oof_pred[i], v8_pred[i], v91_pred[i], int(missense[i])])
    for label, mask in (("ALL", everything), ("MISSENSE", missense)):
        print(f"\n{label} (development estimate)")
        for model_name, m in block(mask).items():
            print(f"  {model_name:16s} BA {m['balanced_accuracy']:.4f}  acc {m['accuracy']:.4f}  path {m['pathogenic_recall']:.4f}  ben {m['benign_recall']:.4f}  AUC {m.get('roc_auc', float('nan')):.4f}  FN {m['FN']} FP {m['FP']}")
    print("\nPaired 95% intervals:", json.dumps(report["paired_ba_intervals_95"]))
    print("\nAblation (ExtraTrees, all rows / missense BA):")
    for name, m in report["ablation_extra_trees"].items():
        print(f"  {name:26s} {m['all']['balanced_accuracy']:.4f} / {m['missense']['balanced_accuracy']:.4f}")
    print(f"\nDone in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
