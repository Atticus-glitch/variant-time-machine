"""Freeze V10 and commit its final-test predictions (pre-registered).

Steps (research/ai-temporal-v10-preregistration.md, "Freeze and final test"):
1. Select and fit V10 on all 10,818 already-opened development rows.
2. Build the July 2026 predictor index and the frozen Future Validation Lock cohort
   (predictor data only; no later ClinVar release is touched).
3. Predict every cohort member, save predictions, and record SHA-256 hashes.

Usage:  python scripts/freeze_v10.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import sqlite3
import subprocess
import sys
import time
import types
from datetime import UTC, date, datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
# v8_presentation imports the Unix-only fcntl for file locks we never call here.
sys.modules.setdefault("fcntl", types.ModuleType("fcntl"))

import run_v10_development as dev  # noqa: E402
from variant_time_machine.ai_temporal_v8 import V8_FEATURE_NAMES  # noqa: E402
from variant_time_machine.config import ClinVarRelease  # noqa: E402
from variant_time_machine.future_candidate_cohort import (  # noqa: E402
    build_future_candidate_identity,
)
from variant_time_machine.historical_variants import (  # noqa: E402
    _build_release_summaries,
    _create_schema,
    _ingest_release,
)
from variant_time_machine.v10_features import (  # noqa: E402
    V10_NEW_FEATURE_NAMES,
    GeneConstraint,
    SnapshotEvidence,
    load_snapshot_rows,
    v10_new_features,
)

OUT = ROOT / "outputs/v10"
JULY_ARCHIVE = ROOT / "data/raw/clinvar/variant_summary_2026-07.txt.gz"
JULY_INDEX = ROOT / "data/processed/v10/predictor_2026_07.sqlite3"
LOCK = ROOT / "outputs/final_validation/future_validation_lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def development_matrix():
    """All 10,818 opened development rows with V10 features (same code as dev run)."""
    base_records, base_x, base_y, base_groups, _ = dev._load_development(
        ROOT / "data/processed/resolved_direction_v2.sqlite3",
        dev.HISTORY_DB,
        ROOT / "outputs/ai_temporal_v7/temporal_test_predictions.csv",
    )
    opened = list(csv.DictReader(open(ROOT / "data/processed/v9_1/v9_1_all_eligible_dataset.csv", encoding="utf-8")))
    opened_x = np.asarray([[float(r[f"feature__{n}"]) for n in V8_FEATURE_NAMES] for r in opened])
    opened_y = np.asarray([int(r["dataset_outcome"] == "moved_toward_pathogenic") for r in opened])
    opened_ids = [r["variation_id"] for r in opened]
    ids_by_role = {"older": [], "newer": opened_ids.copy()}
    for record in base_records:
        ids_by_role[record["development_era"]].append(record["variation_id"])
    rows = dev.raw_rows(ids_by_role)
    constraint = GeneConstraint(dev.GNOMAD)
    evidence = {r: SnapshotEvidence(load_snapshot_rows(dev.HISTORY_DB, r)) for r in ("older", "newer")}
    base_new = np.asarray([v10_new_features(rows[(r["development_era"], r["variation_id"])], evidence[r["development_era"]], constraint) for r in base_records])
    opened_new = np.asarray([v10_new_features(rows[("newer", i)], evidence["newer"], constraint) for i in opened_ids])
    x = np.vstack([np.hstack([base_x, base_new]), np.hstack([opened_x, opened_new])])
    y = np.concatenate([base_y, opened_y])
    groups = np.concatenate([[f"base:{g}" for g in base_groups], [f"opened:{r['component_hash']}" for r in opened]])
    return x, y, groups, constraint


def build_july_index() -> None:
    if JULY_INDEX.exists():
        return
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    archive = lock["future_candidate_cohort"]["predictor_archive"]
    if sha256(JULY_ARCHIVE) != archive["sha256"]:
        raise SystemExit("July 2026 archive hash does not match the lock.")
    JULY_INDEX.parent.mkdir(parents=True, exist_ok=True)
    temporary = JULY_INDEX.with_suffix(".building")
    temporary.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary)
    try:
        _create_schema(connection)
        release = ClinVarRelease(
            label="predictor",
            release_date=date.fromisoformat("2026-07-02"),
            source_url=archive["source_url"],
            expected_size_bytes=archive["size_bytes"],
            expected_sha256=archive["sha256"],
        )
        _ingest_release(connection, release, "predictor", JULY_ARCHIVE, batch_size=20_000, progress=None)
        _build_release_summaries(connection)
        connection.execute("DELETE FROM source_records")
        connection.commit()
    finally:
        connection.close()  # Windows cannot rename a file that is still open
    temporary.rename(JULY_INDEX)


def main() -> None:
    started = time.time()
    OUT.mkdir(parents=True, exist_ok=True)

    print("1/3 Selecting and fitting V10 on all development rows ...", flush=True)
    x, y, groups, constraint = development_matrix()
    values, counts = np.unique(groups, return_counts=True)
    size = dict(zip(values, counts))
    w = np.asarray([1 / size[g] for g in groups])
    name, model, threshold, table = dev.select(x, y, w, groups, dev.candidates(quick=False))
    fitted = dev.fit(model, x, y, w)
    model_path = OUT / "model.joblib"
    joblib.dump(fitted, model_path)
    print(f"   selected {name} @ threshold {threshold:.2f} ({time.time() - started:.0f}s)", flush=True)

    print("2/3 Building the July 2026 predictor index and frozen cohort ...", flush=True)
    build_july_index()
    cohort_dir = OUT / "final_cohort"
    if not (cohort_dir / "future_candidate_membership.csv").exists():
        build_future_candidate_identity(ROOT, cohort_dir)
    membership = list(csv.DictReader(open(cohort_dir / "future_candidate_membership.csv", encoding="utf-8")))
    v8_rows = {r["variation_id"]: r for r in csv.DictReader(open(cohort_dir / "future_unlabeled_features.csv", encoding="utf-8"))}
    print(f"   {len(membership)} cohort members ({time.time() - started:.0f}s)", flush=True)

    print("3/3 Predicting and committing ...", flush=True)
    july_evidence = SnapshotEvidence(load_snapshot_rows(JULY_INDEX, "predictor"))
    member_ids = [r["variation_id"] for r in membership]
    july_rows = {}
    with sqlite3.connect(f"file:{JULY_INDEX}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        for start in range(0, len(member_ids), 500):
            chunk = member_ids[start : start + 500]
            marks = ",".join("?" for _ in chunk)
            query = f"SELECT variation_id, names, gene_symbols FROM variant_release WHERE release_role='predictor' AND variation_id IN ({marks})"
            for row in connection.execute(query, chunk):
                july_rows[str(row["variation_id"])] = dict(row)
    features = np.asarray(
        [
            [float(v8_rows[i][n]) for n in V8_FEATURE_NAMES]
            + list(v10_new_features(july_rows[i], july_evidence, constraint))
            for i in member_ids
        ]
    )
    probability = fitted.predict_proba(features)[:, 1]
    predictions_path = OUT / "final_test_predictions.csv"
    with predictions_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["variation_id", "candidate_component_sha256", "v10_probability", "v10_prediction"])
        for i, row in enumerate(membership):
            writer.writerow([row["variation_id"], row["candidate_component_sha256"], f"{probability[i]:.10f}", "pathogenic" if probability[i] >= threshold else "benign"])

    git = subprocess.run(["git", "-c", "safe.directory=*", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    manifest = {
        "status": "V10_FROZEN_PREDICTIONS_COMMITTED_BEFORE_ANY_LATER_RELEASE",
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "preregistration": {"path": "research/ai-temporal-v10-preregistration.md", "sha256": sha256(ROOT / "research/ai-temporal-v10-preregistration.md")},
        "git_head_before_freeze": git,
        "selected_candidate": name,
        "threshold": threshold,
        "candidate_table_all_development_rows": table,
        "feature_names": list(V8_FEATURE_NAMES) + list(V10_NEW_FEATURE_NAMES),
        "development_rows": int(len(y)),
        "development_pathogenic": int(y.sum()),
        "model": {"path": "outputs/v10/model.joblib", "sha256": sha256(model_path)},
        "code_sha256": {p: sha256(ROOT / p) for p in ("src/variant_time_machine/v10_features.py", "scripts/run_v10_development.py", "scripts/freeze_v10.py")},
        "inputs_sha256": {
            "gnomad_constraint": sha256(dev.GNOMAD),
            "july_2026_archive": sha256(JULY_ARCHIVE),
            "future_validation_lock": sha256(LOCK),
            "cohort_membership": sha256(cohort_dir / "future_candidate_membership.csv"),
        },
        "final_test_predictions": {"path": "outputs/v10/final_test_predictions.csv", "rows": len(membership), "predicted_pathogenic": int((probability >= threshold).sum()), "sha256": sha256(predictions_path)},
        "environment": {"python": platform.python_version(), "scikit_learn": sklearn.__version__, "numpy": np.__version__, "platform": platform.platform()},
        "rule": "No ClinVar release dated after 2026-07-02 was downloaded, opened or queried before this manifest was written.",
    }
    (OUT / "v10_freeze_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("selected_candidate", "threshold", "final_test_predictions")}, indent=2))
    print(f"Done in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
