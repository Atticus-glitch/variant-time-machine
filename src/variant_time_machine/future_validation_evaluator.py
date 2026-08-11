"""Append-only completion gate for future V9.1 validation outputs."""

from __future__ import annotations

import csv
import gzip
import json
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from variant_time_machine.future_candidate_cohort import build_future_candidate_identity
from variant_time_machine.model_registry import compute_binary_metrics
from variant_time_machine.v8_presentation import sha256_file

OUTPUT_ROOT = Path("outputs/final_validation")
COMMITMENT_FILENAME = "v9_1_prediction_commitment.json"
ANCHOR_FILENAME = "v9_1_prediction_git_anchor.json"
MEMBERSHIP_FILENAME = "future_candidate_membership.csv"
EXCLUSION_FILENAME = "future_prior_exclusion_ledger.csv"
FEATURES_FILENAME = "future_unlabeled_features.csv"
PREDICTIONS_FILENAME = "v9_1_final_predictions.csv"
METRICS_FILENAME = "v9_1_final_metrics.json"
REPORT_FILENAME = "v9_1_final_report.md"
ANSWER_METADATA_FILENAME = "future_answer_snapshot_metadata.json"
FINAL_ANCHOR_FILENAME = "v9_1_final_result_git_anchor.json"
IDENTITY_MANIFEST_FILENAME = "future_candidate_identity_manifest.json"
LABELED_OUTCOMES_FILENAME = "future_labeled_outcomes.csv"
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
GIT_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
GITHUB_API_COMMIT_PREFIX = (
    "https://api.github.com/repos/Atticus-glitch/variant-time-machine/commits/"
)
GITHUB_API_COMMENT_PREFIX = (
    "https://api.github.com/repos/Atticus-glitch/variant-time-machine/comments/"
)
REQUIRED_PREDICTION_COLUMNS = (
    "variation_id",
    "component_hash",
    "consequence",
    "v9_1_probability",
    "v9_1_prediction",
)
REQUIRED_OUTCOME_COLUMNS = (
    "variation_id",
    "component_hash",
    "outcome_status",
    "actual_outcome",
    "answer_classification",
    "answer_allele_ids",
    "answer_origin_scope",
    "exclusion_reason",
)
ALLOWED_EXCLUSION_REASONS = {
    "missing_from_answer_snapshot",
    "unresolved_outcome",
    "conflicting_outcome",
    "allele_identity_changed",
    "scope_changed",
    "ambiguous_answer",
}
REQUIRED_METRICS = {
    "test_size",
    "prediction_rows",
    "eligible_outcome_rows",
    "outcome_exclusion_counts",
    "accuracy",
    "balanced_accuracy",
    "component_weighted_balanced_accuracy",
    "macro_f1",
    "benign_recall",
    "pathogenic_recall",
    "false_positives",
    "false_negatives",
    "confusion_matrix",
    "bootstrap_intervals",
    "calibration",
    "brier_score",
    "majority_baseline",
    "consequence_only_baseline",
    "predictions_sha256_before_labels",
    "candidate_membership_sha256",
    "answer_snapshot_date",
    "answer_snapshot_sha256",
    "labeled_outcomes_sha256",
    "evaluated_at_utc",
    "one_time_evaluation_integrity_passed",
    "predictions_frozen_before_labels",
}


class FutureValidationEvaluationError(RuntimeError):
    """Raised when future validation violates its append-only completion gate."""


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise FutureValidationEvaluationError(f"Expected a JSON object: {path}")
    return value


def _git_committed_bytes(
    root: Path, commit: str, relative: str
) -> tuple[bytes, datetime]:
    if not GIT_COMMIT_PATTERN.fullmatch(commit):
        raise FutureValidationEvaluationError("Prediction Git anchor is invalid.")
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", commit, "HEAD"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if ancestor.returncode != 0:
        raise FutureValidationEvaluationError(
            "Prediction commitment Git anchor is not in current history."
        )
    shown = subprocess.run(
        ["git", "show", f"{commit}:{relative}"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if shown.returncode != 0:
        raise FutureValidationEvaluationError(
            "Prediction commitment did not exist at its Git anchor."
        )
    timestamp = subprocess.run(
        ["git", "show", "-s", "--format=%cI", commit],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if timestamp.returncode != 0:
        raise FutureValidationEvaluationError("Git anchor timestamp is unavailable.")
    try:
        committed_at = datetime.fromisoformat(timestamp.stdout.strip())
    except ValueError as exc:
        raise FutureValidationEvaluationError(
            "Git anchor timestamp is invalid."
        ) from exc
    return shown.stdout, committed_at


def _github_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise FutureValidationEvaluationError(
            "Required GitHub publication evidence is unavailable."
        ) from exc
    if not isinstance(payload, dict):
        raise FutureValidationEvaluationError("GitHub publication evidence is invalid.")
    return payload


def _verify_public_github_commit(commit: str) -> None:
    """Require the named commit to be externally visible on the GitHub remote."""
    if not GIT_COMMIT_PATTERN.fullmatch(commit):
        raise FutureValidationEvaluationError("Public Git commit is invalid.")
    payload = _github_json(GITHUB_API_COMMIT_PREFIX + commit)
    if payload.get("sha") != commit:
        raise FutureValidationEvaluationError(
            "GitHub returned a different public commit."
        )


def _verify_public_prediction_timestamp(
    anchor: dict[str, Any], commitment: dict[str, Any]
) -> datetime:
    """Verify an unedited GitHub-server timestamp binding predictions to the lock."""
    api_url = anchor.get("github_timestamp_api_url")
    if not isinstance(api_url, str) or not api_url.startswith(
        GITHUB_API_COMMENT_PREFIX
    ) or not api_url.removeprefix(GITHUB_API_COMMENT_PREFIX).isdecimal():
        raise FutureValidationEvaluationError(
            "Prediction anchor lacks a valid GitHub commit-comment timestamp."
        )
    payload = _github_json(api_url)
    expected_body = json.dumps(
        {
            "event": "variant_time_machine_pre_label_prediction_commitment",
            "future_validation_lock_sha256": commitment[
                "future_validation_lock_sha256"
            ],
            "git_commit": anchor["git_commit"],
            "predictions_sha256": commitment["predictions_sha256"],
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    if (
        payload.get("commit_id") != anchor.get("git_commit")
        or payload.get("body") != expected_body
        or payload.get("user", {}).get("login") != "Atticus-glitch"
        or payload.get("created_at") != payload.get("updated_at")
    ):
        raise FutureValidationEvaluationError(
            "GitHub timestamp does not bind the frozen prediction commitment."
        )
    try:
        timestamp = datetime.fromisoformat(
            payload["created_at"].replace("Z", "+00:00")
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise FutureValidationEvaluationError(
            "GitHub server timestamp is unavailable."
        ) from exc
    return timestamp


def _csv_keys(
    path: Path, required: tuple[str, ...]
) -> tuple[list[str], set[tuple[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        if not set(required).issubset(columns):
            raise FutureValidationEvaluationError(f"CSV schema is incomplete: {path}")
        rows = list(reader)
    keys = {
        (
            row["variation_id"],
            row.get(
                "component_hash", row.get("candidate_component_sha256", "")
            ),
        )
        for row in rows
    }
    if len(keys) != len(rows):
        raise FutureValidationEvaluationError(
            f"CSV identity keys are duplicated: {path}"
        )
    return columns, keys


def _component_weighted_balanced_accuracy(rows: list[dict[str, Any]]) -> float:
    counts: dict[str, int] = {}
    for row in rows:
        component = row["component_hash"]
        counts[component] = counts.get(component, 0) + 1
    recalls = []
    for actual in ("moved_toward_benign", "moved_toward_pathogenic"):
        selected = [row for row in rows if row["actual_outcome"] == actual]
        denominator = sum(1 / counts[row["component_hash"]] for row in selected)
        numerator = sum(
            1 / counts[row["component_hash"]]
            for row in selected
            if row["v9_1_prediction"] == actual
        )
        recalls.append(numerator / denominator if denominator else 0.0)
    return sum(recalls) / 2


def _direct_metric_bundle(rows: list[dict[str, Any]]) -> dict[str, Any]:
    actual = [row["actual_outcome"] for row in rows]
    predicted = [row["v9_1_prediction"] for row in rows]
    basic = compute_binary_metrics(actual, predicted)
    probabilities = np.asarray([row["v9_1_probability"] for row in rows])
    targets = np.asarray(
        [value == "moved_toward_pathogenic" for value in actual], dtype=float
    )
    majority = max(
        ("moved_toward_benign", "moved_toward_pathogenic"), key=actual.count
    )
    consequence_predictions = [
        "moved_toward_pathogenic"
        if row["consequence"]
        in {"loss_of_function", "canonical_splice", "missense"}
        else "moved_toward_benign"
        for row in rows
    ]
    calibration = []
    for lower in np.arange(0, 1, 0.1):
        upper = lower + 0.1
        selected = (probabilities >= lower) & (
            probabilities <= upper if upper >= 1 else probabilities < upper
        )
        if selected.any():
            calibration.append(
                {
                    "lower": float(lower),
                    "upper": float(upper),
                    "records": int(selected.sum()),
                    "mean_probability": float(probabilities[selected].mean()),
                    "observed_pathogenic_fraction": float(targets[selected].mean()),
                }
            )
    matrix = basic["confusion_matrix"]
    return {
        "accuracy": basic["accuracy"],
        "balanced_accuracy": basic["balanced_accuracy"],
        "component_weighted_balanced_accuracy": (
            _component_weighted_balanced_accuracy(rows)
        ),
        "macro_f1": basic["macro_f1"],
        "benign_recall": basic["benign_recall"],
        "pathogenic_recall": basic["pathogenic_recall"],
        "false_positives": matrix["actual_benign"]["predicted_pathogenic"],
        "false_negatives": matrix["actual_pathogenic"]["predicted_benign"],
        "confusion_matrix": matrix,
        "brier_score": float(np.mean((probabilities - targets) ** 2)),
        "calibration": calibration,
        "majority_baseline": compute_binary_metrics(
            actual, [majority] * len(actual)
        ),
        "consequence_only_baseline": compute_binary_metrics(
            actual, consequence_predictions
        ),
    }


def _bootstrap_intervals(rows: list[dict[str, Any]]) -> dict[str, list[float]]:
    by_component: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_component.setdefault(row["component_hash"], []).append(row)
    components = sorted(by_component)
    random = np.random.default_rng(223607)
    names = (
        "accuracy",
        "component_weighted_balanced_accuracy",
        "macro_f1",
        "benign_recall",
        "pathogenic_recall",
    )
    values = {name: [] for name in names}
    for _ in range(10_000):
        sample = random.choice(components, size=len(components), replace=True)
        sampled = [
            {**row, "component_hash": f"bootstrap-draw-{draw}:{component}"}
            for draw, component in enumerate(sample)
            for row in by_component[component]
        ]
        metrics = _direct_metric_bundle(sampled)
        for name in names:
            values[name].append(metrics[name])
    return {
        name: [
            float(np.quantile(result, 0.025)),
            float(np.quantile(result, 0.975)),
        ]
        for name, result in values.items()
    }


def _same_value(actual: object, expected: object) -> bool:
    if isinstance(expected, float):
        return isinstance(actual, (int, float)) and not isinstance(
            actual, bool
        ) and abs(float(actual) - expected) <= 1e-12
    if isinstance(expected, dict):
        return isinstance(actual, dict) and set(actual) == set(expected) and all(
            _same_value(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            _same_value(left, right)
            for left, right in zip(actual, expected, strict=True)
        )
    return actual == expected


def _validate_recomputed_metrics(
    metrics: dict[str, Any], evaluated_rows: list[dict[str, Any]]
) -> None:
    recomputed = _direct_metric_bundle(evaluated_rows)
    recomputed["bootstrap_intervals"] = _bootstrap_intervals(evaluated_rows)
    for field, expected in recomputed.items():
        if not _same_value(metrics.get(field), expected):
            raise FutureValidationEvaluationError(
                f"Final metric was not reproduced from row-level outcomes: {field}"
            )


def _outcome_direction(classifications: set[str]) -> str | None:
    benign = {"Benign", "Likely benign", "Benign/Likely benign"}
    pathogenic = {
        "Pathogenic",
        "Likely pathogenic",
        "Pathogenic/Likely pathogenic",
    }
    directions = set()
    for value in classifications:
        if value in benign:
            directions.add("moved_toward_benign")
        elif value in pathogenic:
            directions.add("moved_toward_pathogenic")
        else:
            return None
    return next(iter(directions)) if len(directions) == 1 else None


def _write_expected_labeled_outcomes(
    root: Path, answer: dict[str, Any], destination: Path
) -> None:
    output = root / OUTPUT_ROOT
    with (output / MEMBERSHIP_FILENAME).open(
        encoding="utf-8", newline=""
    ) as handle:
        membership = list(csv.DictReader(handle))
    by_id = {row["variation_id"]: row for row in membership}
    answers = {
        identifier: {"alleles": set(), "origins": set(), "classifications": set()}
        for identifier in by_id
    }
    archive = root / answer["path"]
    with gzip.open(archive, mode="rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {
            "VariationID",
            "#AlleleID",
            "ClinicalSignificance",
            "OriginSimple",
        }
        if not required.issubset(reader.fieldnames or []):
            raise FutureValidationEvaluationError(
                "Future answer archive schema is incomplete."
            )
        for row in reader:
            identifier = (row.get("VariationID") or "").strip()
            if identifier not in answers:
                continue
            allele = (row.get("#AlleleID") or "").strip()
            origin = (row.get("OriginSimple") or "").strip().casefold()
            classification = (row.get("ClinicalSignificance") or "").strip()
            if allele:
                answers[identifier]["alleles"].add(allele)
            if origin:
                answers[identifier]["origins"].add(origin)
            if classification:
                answers[identifier]["classifications"].add(classification)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=REQUIRED_OUTCOME_COLUMNS,
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writeheader()
        for identifier in sorted(by_id, key=int):
            member = by_id[identifier]
            answer_row = answers[identifier]
            predictor_alleles = set(json.loads(member["predictor_allele_ids"]))
            alleles = answer_row["alleles"]
            origins = answer_row["origins"]
            classifications = answer_row["classifications"]
            status = "excluded"
            actual = ""
            reason = ""
            if not alleles and not origins and not classifications:
                reason = "missing_from_answer_snapshot"
            elif alleles != predictor_alleles:
                reason = "allele_identity_changed"
            elif origins != {"germline"}:
                reason = "scope_changed"
            elif classifications == {"Uncertain significance"}:
                reason = "unresolved_outcome"
            else:
                direction = _outcome_direction(classifications)
                if direction is not None:
                    status = "evaluated"
                    actual = direction
                elif any(
                    value
                    in {
                        "Benign",
                        "Likely benign",
                        "Benign/Likely benign",
                        "Pathogenic",
                        "Likely pathogenic",
                        "Pathogenic/Likely pathogenic",
                    }
                    for value in classifications
                ):
                    reason = "conflicting_outcome"
                else:
                    reason = "ambiguous_answer"
            writer.writerow(
                {
                    "variation_id": identifier,
                    "component_hash": member["candidate_component_sha256"],
                    "outcome_status": status,
                    "actual_outcome": actual,
                    "answer_classification": json.dumps(
                        sorted(classifications), separators=(",", ":")
                    ),
                    "answer_allele_ids": json.dumps(
                        sorted(alleles), separators=(",", ":")
                    ),
                    "answer_origin_scope": json.dumps(
                        sorted(origins), separators=(",", ":")
                    ),
                    "exclusion_reason": reason,
                }
            )


def _verify_labeled_outcomes(
    root: Path, answer: dict[str, Any], outcomes_path: Path
) -> None:
    with tempfile.TemporaryDirectory(prefix="future-answer-") as temporary:
        expected = Path(temporary) / LABELED_OUTCOMES_FILENAME
        _write_expected_labeled_outcomes(root, answer, expected)
        if expected.read_bytes() != outcomes_path.read_bytes():
            raise FutureValidationEvaluationError(
                "Labeled outcomes were not reproduced from the authenticated archive."
            )


def _verify_frozen_inference(root: Path, lock: dict[str, Any]) -> None:
    output = root / OUTPUT_ROOT
    ordered_features = lock["v9_1_candidate"]["frozen_feature_list"][
        "ordered_features"
    ]
    with (output / FEATURES_FILENAME).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if list(reader.fieldnames or []) != ["variation_id", *ordered_features]:
            raise FutureValidationEvaluationError(
                "Unlabeled feature order differs from the frozen 64-feature list."
            )
        feature_rows = list(reader)
    try:
        matrix = np.asarray(
            [
                [float(row[feature]) for feature in ordered_features]
                for row in feature_rows
            ],
            dtype=float,
        )
    except (TypeError, ValueError) as exc:
        raise FutureValidationEvaluationError(
            "Unlabeled features are invalid."
        ) from exc
    if matrix.shape != (len(feature_rows), 64) or not np.isfinite(matrix).all():
        raise FutureValidationEvaluationError("Unlabeled feature matrix is invalid.")
    artifact = root / lock["v9_1_candidate"]["artifact_path"]
    bundle = joblib.load(artifact)
    selection = lock["v9_1_candidate"]["frozen_candidate_selection_rules"]
    if (
        bundle.get("family") != selection["selected_family"]
        or bundle.get("configuration") != selection["selected_configuration"]
        or list(bundle.get("feature_names", ())) != ordered_features
        or str(bundle.get("threshold"))
        != lock["v9_1_candidate"]["primary_threshold_exact"]
        or bundle.get("calibrator") is not None
        or bundle.get("score_kind") != "probability"
    ):
        raise FutureValidationEvaluationError("Frozen V9.1 model metadata changed.")
    probabilities = bundle["base_model"].predict_proba(matrix)[:, 1]
    with (output / PREDICTIONS_FILENAME).open(
        encoding="utf-8", newline=""
    ) as handle:
        predictions = list(csv.DictReader(handle))
    by_id = {row["variation_id"]: row for row in predictions}
    if set(by_id) != {row["variation_id"] for row in feature_rows}:
        raise FutureValidationEvaluationError(
            "Prediction identities differ from unlabeled features."
        )
    consequence_names = (
        "loss_of_function",
        "canonical_splice",
        "missense",
        "synonymous",
        "inframe_indel",
        "noncoding",
        "unrecognized",
    )
    threshold = Decimal(lock["v9_1_candidate"]["primary_threshold_exact"])
    for feature_row, probability in zip(feature_rows, probabilities, strict=True):
        prediction = by_id[feature_row["variation_id"]]
        if abs(float(prediction["v9_1_probability"]) - float(probability)) > 1e-12:
            raise FutureValidationEvaluationError(
                "A probability was not reproduced by frozen V9.1."
            )
        expected_prediction = (
            "moved_toward_pathogenic"
            if Decimal(str(float(probability))) >= threshold
            else "moved_toward_benign"
        )
        recorded = {
            "pathogenic": "moved_toward_pathogenic",
            "benign": "moved_toward_benign",
            "moved_toward_pathogenic": "moved_toward_pathogenic",
            "moved_toward_benign": "moved_toward_benign",
        }.get(prediction["v9_1_prediction"])
        if recorded != expected_prediction:
            raise FutureValidationEvaluationError(
                "A prediction does not use frozen V9.1 and its threshold."
            )
        active = [
            name
            for name in consequence_names
            if float(feature_row[f"consequence_{name}"]) == 1.0
        ]
        if active != [prediction["consequence"]]:
            raise FutureValidationEvaluationError(
                "Prediction consequence differs from frozen features."
            )


def _verify_deterministic_membership(root: Path, commitment: dict[str, Any]) -> None:
    output = root / OUTPUT_ROOT
    temporary = Path(tempfile.mkdtemp(prefix="future-cohort-recheck-"))
    try:
        rebuilt_dir = temporary / "identity"
        rebuilt = build_future_candidate_identity(root, rebuilt_dir)
        if rebuilt["membership_sha256"] != commitment[
            "candidate_membership_sha256"
        ] or rebuilt["prior_exclusion_ledger_sha256"] != commitment[
            "prior_exclusion_ledger_sha256"
        ] or rebuilt["unlabeled_features_sha256"] != commitment[
            "unlabeled_features_sha256"
        ]:
            raise FutureValidationEvaluationError(
                "Candidate membership was not reproduced by the frozen builder."
            )
        if (rebuilt_dir / MEMBERSHIP_FILENAME).read_bytes() != (
            output / MEMBERSHIP_FILENAME
        ).read_bytes() or (rebuilt_dir / EXCLUSION_FILENAME).read_bytes() != (
            output / EXCLUSION_FILENAME
        ).read_bytes() or (rebuilt_dir / FEATURES_FILENAME).read_bytes() != (
            output / FEATURES_FILENAME
        ).read_bytes():
            raise FutureValidationEvaluationError(
                "Candidate files differ from deterministic reconstruction."
            )
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def _validate_prediction_commitment(
    root: Path, lock: dict[str, Any]
) -> dict[str, Any]:
    output = root / OUTPUT_ROOT
    commitment_path = output / COMMITMENT_FILENAME
    anchor_path = output / ANCHOR_FILENAME
    if not commitment_path.is_file() or not anchor_path.is_file():
        raise FutureValidationEvaluationError(
            "Predictions require a Git-anchored before-label commitment."
        )
    commitment = _load_json(commitment_path)
    anchor = _load_json(anchor_path)
    if commitment.get("labels_loaded") is not False:
        raise FutureValidationEvaluationError("Prediction commitment followed labels.")
    if commitment.get("future_outcome_labels_used") is not False:
        raise FutureValidationEvaluationError("Predictor files used future outcomes.")
    if commitment.get("artifact_sha256") != lock["v9_1_candidate"]["artifact_sha256"]:
        raise FutureValidationEvaluationError("Predictions used a different artifact.")
    if commitment.get("threshold_exact") != lock["v9_1_candidate"][
        "primary_threshold_exact"
    ]:
        raise FutureValidationEvaluationError("Predictions used a different threshold.")
    lock_path = root / "outputs/final_validation/future_validation_lock.json"
    if commitment.get("future_validation_lock_sha256") != sha256_file(lock_path):
        raise FutureValidationEvaluationError(
            "Prediction commitment cites another lock."
        )
    if commitment.get("future_validation_payload_sha256") != lock["integrity"][
        "payload_sha256"
    ]:
        raise FutureValidationEvaluationError(
            "Prediction commitment cites another lock payload."
        )
    lock_commit = commitment.get("future_validation_lock_git_commit", "")
    committed_lock, _ = _git_committed_bytes(
        root, lock_commit, str(lock_path.relative_to(root))
    )
    if committed_lock != lock_path.read_bytes():
        raise FutureValidationEvaluationError(
            "Future Validation Lock differs from its published Git commit."
        )
    _verify_public_github_commit(lock_commit)
    files = {
        "candidate_identity_manifest_sha256": output / IDENTITY_MANIFEST_FILENAME,
        "candidate_membership_sha256": output / MEMBERSHIP_FILENAME,
        "prior_exclusion_ledger_sha256": output / EXCLUSION_FILENAME,
        "unlabeled_features_sha256": output / FEATURES_FILENAME,
        "predictions_sha256": output / PREDICTIONS_FILENAME,
    }
    for field, path in files.items():
        expected = commitment.get(field)
        if not isinstance(expected, str) or not SHA256_PATTERN.fullmatch(expected):
            raise FutureValidationEvaluationError(
                f"Commitment hash is invalid: {field}"
            )
        if not path.is_file() or sha256_file(path) != expected:
            raise FutureValidationEvaluationError(
                f"Committed predictor file changed: {path}"
            )
    identity_manifest = _load_json(output / IDENTITY_MANIFEST_FILENAME)
    if identity_manifest.get("status") != "PREDICTOR_ONLY_COHORT_MATERIALIZED":
        raise FutureValidationEvaluationError("Candidate identity manifest is invalid.")
    if identity_manifest.get("future_outcome_labels_used") is not False:
        raise FutureValidationEvaluationError(
            "Candidate identities used future labels."
        )
    if identity_manifest.get("builder_sha256") != lock["future_candidate_cohort"][
        "builder_sha256"
    ]:
        raise FutureValidationEvaluationError("Candidate cohort used another builder.")
    if identity_manifest.get("future_validation_payload_sha256") != lock[
        "integrity"
    ]["payload_sha256"]:
        raise FutureValidationEvaluationError("Candidate cohort used another lock.")
    if identity_manifest.get("predictor_archive_sha256") != lock[
        "future_candidate_cohort"
    ]["predictor_archive"]["sha256"]:
        raise FutureValidationEvaluationError(
            "Candidate cohort used another predictor."
        )
    if identity_manifest.get("membership_sha256") != commitment[
        "candidate_membership_sha256"
    ] or identity_manifest.get("prior_exclusion_ledger_sha256") != commitment[
        "prior_exclusion_ledger_sha256"
    ] or identity_manifest.get("unlabeled_features_sha256") != commitment[
        "unlabeled_features_sha256"
    ]:
        raise FutureValidationEvaluationError(
            "Candidate files differ from the deterministic builder manifest."
        )
    expected_prior = {
        item["path"]: item["sha256"]
        for item in lock["future_candidate_cohort"]["prior_exposure_sources"]
    }
    if identity_manifest.get("prior_exposure_source_hashes") != expected_prior:
        raise FutureValidationEvaluationError(
            "Candidate cohort used different prior exposures."
        )

    relative = str(commitment_path.relative_to(root))
    committed, committed_at = _git_committed_bytes(
        root, anchor.get("git_commit", ""), relative
    )
    if committed != commitment_path.read_bytes():
        raise FutureValidationEvaluationError(
            "Prediction commitment differs from its pre-label Git anchor."
        )
    expected_url = (
        "https://github.com/Atticus-glitch/variant-time-machine/commit/"
        f"{anchor.get('git_commit', '')}"
    )
    if anchor.get("public_commit_url") != expected_url:
        raise FutureValidationEvaluationError(
            "Prediction Git anchor lacks its frozen public URL."
        )
    _verify_public_github_commit(anchor["git_commit"])
    published_at = _verify_public_prediction_timestamp(anchor, commitment)

    _, membership_keys = _csv_keys(
        output / MEMBERSHIP_FILENAME,
        ("variation_id", "candidate_component_sha256"),
    )
    prediction_columns, prediction_keys = _csv_keys(
        output / PREDICTIONS_FILENAME, REQUIRED_PREDICTION_COLUMNS
    )
    if membership_keys != prediction_keys:
        raise FutureValidationEvaluationError(
            "Prediction identities differ from frozen candidate membership."
        )
    if prediction_columns != commitment.get("prediction_columns"):
        raise FutureValidationEvaluationError(
            "Prediction column order differs from the commitment."
        )
    if len(prediction_keys) != commitment.get("prediction_rows"):
        raise FutureValidationEvaluationError(
            "Prediction row count differs from the commitment."
        )
    with (output / FEATURES_FILENAME).open(encoding="utf-8", newline="") as handle:
        feature_rows = list(csv.DictReader(handle))
    feature_ids = [row.get("variation_id", "") for row in feature_rows]
    if len(feature_ids) != len(set(feature_ids)) or set(feature_ids) != {
        key[0] for key in membership_keys
    }:
        raise FutureValidationEvaluationError(
            "Unlabeled feature identities differ from candidate membership."
        )
    _verify_frozen_inference(root, lock)
    commitment["_validated_git_commit"] = anchor["git_commit"]
    commitment["_validated_git_committed_at"] = committed_at.isoformat()
    commitment["_validated_git_published_at"] = published_at.isoformat()
    return commitment


def future_completion_status(
    root: Path,
    lock: dict[str, Any],
    answer_validator: Callable[[dict[str, Any], dict[str, Any]], object],
) -> dict[str, Any] | None:
    """Validate prediction-only or completed future outputs without editing the lock."""
    root = Path(root).resolve()
    output = root / OUTPUT_ROOT
    predictor_paths = [
        output / filename
        for filename in (
            IDENTITY_MANIFEST_FILENAME,
            COMMITMENT_FILENAME,
            ANCHOR_FILENAME,
            MEMBERSHIP_FILENAME,
            EXCLUSION_FILENAME,
            FEATURES_FILENAME,
            PREDICTIONS_FILENAME,
        )
    ]
    final_paths = [output / METRICS_FILENAME, output / REPORT_FILENAME]
    answer_path = output / ANSWER_METADATA_FILENAME
    outcomes_path = output / LABELED_OUTCOMES_FILENAME
    if not any(
        path.exists()
        for path in (*predictor_paths, *final_paths, answer_path, outcomes_path)
    ):
        return None
    commitment = _validate_prediction_commitment(root, lock)
    if not any(path.exists() for path in final_paths):
        return {
            "status": "PREDICTIONS_SEALED_WAITING_FOR_FUTURE_LABELS",
            "final_test_evaluated": False,
        }
    if not all(path.is_file() for path in final_paths):
        raise FutureValidationEvaluationError(
            "Final metrics and report must appear together."
        )
    if not answer_path.is_file() or not outcomes_path.is_file():
        raise FutureValidationEvaluationError(
            "Final validation requires future snapshot metadata and labeled outcomes."
        )
    answer = _load_json(answer_path)
    answer_validator(lock, answer)
    _verify_deterministic_membership(root, commitment)
    _verify_labeled_outcomes(root, answer, outcomes_path)
    if answer.get("prediction_git_commit") != commitment[
        "_validated_git_commit"
    ]:
        raise FutureValidationEvaluationError(
            "Answer acquisition cites another prediction Git anchor."
        )
    if answer.get("public_anchor_verified_before_download") is not True:
        raise FutureValidationEvaluationError(
            "The prediction Git anchor was not verified before download."
        )
    try:
        retrieved_at = datetime.fromisoformat(answer["retrieved_at_utc"])
        published_at = datetime.fromisoformat(
            commitment["_validated_git_published_at"]
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise FutureValidationEvaluationError(
            "Answer acquisition timestamps are invalid."
        ) from exc
    if retrieved_at <= published_at:
        raise FutureValidationEvaluationError(
            "Future archive was acquired before the public prediction Git anchor."
        )
    metrics = _load_json(output / METRICS_FILENAME)
    missing = sorted(REQUIRED_METRICS - set(metrics))
    if missing:
        raise FutureValidationEvaluationError(
            "Final metrics are incomplete: " + ", ".join(missing)
        )
    if metrics["answer_snapshot_date"] != answer["release_date"]:
        raise FutureValidationEvaluationError("Metrics use a different answer date.")
    if metrics["answer_snapshot_sha256"] != answer["archive_sha256"]:
        raise FutureValidationEvaluationError("Metrics use a different answer archive.")
    if metrics["labeled_outcomes_sha256"] != sha256_file(outcomes_path):
        raise FutureValidationEvaluationError("Metrics use different labeled outcomes.")
    if metrics["predictions_sha256_before_labels"] != commitment["predictions_sha256"]:
        raise FutureValidationEvaluationError("Metrics use different predictions.")
    if metrics["candidate_membership_sha256"] != commitment[
        "candidate_membership_sha256"
    ]:
        raise FutureValidationEvaluationError("Metrics use different membership.")
    with (output / PREDICTIONS_FILENAME).open(
        encoding="utf-8", newline=""
    ) as handle:
        predictions = list(csv.DictReader(handle))
    with outcomes_path.open(encoding="utf-8", newline="") as handle:
        outcome_reader = csv.DictReader(handle)
        if tuple(outcome_reader.fieldnames or ()) != REQUIRED_OUTCOME_COLUMNS:
            raise FutureValidationEvaluationError("Labeled outcome schema changed.")
        outcomes = list(outcome_reader)
    prediction_by_key = {
        (row["variation_id"], row["component_hash"]): row for row in predictions
    }
    outcome_by_key = {
        (row["variation_id"], row["component_hash"]): row for row in outcomes
    }
    if len(outcome_by_key) != len(outcomes) or set(outcome_by_key) != set(
        prediction_by_key
    ):
        raise FutureValidationEvaluationError(
            "Labeled outcomes do not reconcile row-by-row to sealed predictions."
        )
    evaluated_rows = []
    derived_exclusions: dict[str, int] = {}
    threshold = Decimal(lock["v9_1_candidate"]["primary_threshold_exact"])
    for key, outcome in outcome_by_key.items():
        prediction = prediction_by_key[key]
        try:
            probability = Decimal(prediction["v9_1_probability"])
        except (ArithmeticError, ValueError) as exc:
            raise FutureValidationEvaluationError(
                "A sealed probability is invalid."
            ) from exc
        if probability < 0 or probability > 1:
            raise FutureValidationEvaluationError(
                "A sealed probability is outside zero to one."
            )
        expected_prediction = (
            "moved_toward_pathogenic"
            if probability >= threshold
            else "moved_toward_benign"
        )
        recorded_prediction = {
            "pathogenic": "moved_toward_pathogenic",
            "benign": "moved_toward_benign",
            "moved_toward_pathogenic": "moved_toward_pathogenic",
            "moved_toward_benign": "moved_toward_benign",
        }.get(prediction["v9_1_prediction"])
        if recorded_prediction != expected_prediction:
            raise FutureValidationEvaluationError(
                "A sealed prediction does not use the frozen threshold."
            )
        if outcome["outcome_status"] == "evaluated":
            if outcome["actual_outcome"] not in {
                "moved_toward_benign",
                "moved_toward_pathogenic",
            } or outcome["exclusion_reason"]:
                raise FutureValidationEvaluationError(
                    "An evaluated outcome row is invalid."
                )
            evaluated_rows.append(
                {
                    **prediction,
                    "v9_1_probability": float(probability),
                    "v9_1_prediction": recorded_prediction,
                    "actual_outcome": outcome["actual_outcome"],
                }
            )
        elif outcome["outcome_status"] == "excluded":
            reason = outcome["exclusion_reason"]
            if (
                reason not in ALLOWED_EXCLUSION_REASONS
                or outcome["actual_outcome"]
            ):
                raise FutureValidationEvaluationError(
                    "An excluded outcome row is invalid."
                )
            derived_exclusions[reason] = derived_exclusions.get(reason, 0) + 1
        else:
            raise FutureValidationEvaluationError("Outcome status is invalid.")

    prediction_rows = int(commitment["prediction_rows"])
    eligible = len(evaluated_rows)
    if not evaluated_rows or {
        row["actual_outcome"] for row in evaluated_rows
    } != {"moved_toward_benign", "moved_toward_pathogenic"}:
        raise FutureValidationEvaluationError(
            "Final metrics require nonempty outcomes from both classes."
        )
    exclusions = metrics["outcome_exclusion_counts"]
    if not isinstance(exclusions, dict) or any(
        not isinstance(value, int) or isinstance(value, bool) or value < 0
        for value in exclusions.values()
    ):
        raise FutureValidationEvaluationError(
            "Outcome exclusion accounting is invalid."
        )
    if (
        eligible != metrics["test_size"]
        or eligible != metrics["eligible_outcome_rows"]
        or eligible + sum(exclusions.values()) != prediction_rows
        or exclusions != derived_exclusions
    ):
        raise FutureValidationEvaluationError(
            "Evaluated and excluded outcomes do not reconcile to sealed predictions."
        )
    if metrics["prediction_rows"] != prediction_rows:
        raise FutureValidationEvaluationError("Metric prediction count changed.")
    _validate_recomputed_metrics(metrics, evaluated_rows)
    if metrics["one_time_evaluation_integrity_passed"] is not True:
        raise FutureValidationEvaluationError("One-time evaluation integrity failed.")
    if metrics["predictions_frozen_before_labels"] is not True:
        raise FutureValidationEvaluationError(
            "Predictions were not frozen before labels."
        )
    report = (output / REPORT_FILENAME).read_text(encoding="utf-8")
    if len(report.strip()) < 200 or "not clinical validation" not in report.casefold():
        raise FutureValidationEvaluationError(
            "Final report is incomplete or lacks its scientific boundary."
        )
    final_anchor_path = output / FINAL_ANCHOR_FILENAME
    if not final_anchor_path.is_file():
        raise FutureValidationEvaluationError(
            "Completed outputs require a separate final-result Git anchor."
        )
    final_anchor = _load_json(final_anchor_path)
    final_commit = final_anchor.get("git_commit", "")
    for filename in (
        LABELED_OUTCOMES_FILENAME,
        METRICS_FILENAME,
        REPORT_FILENAME,
        ANSWER_METADATA_FILENAME,
    ):
        path = output / filename
        committed, _ = _git_committed_bytes(
            root, final_commit, str(path.relative_to(root))
        )
        if committed != path.read_bytes():
            raise FutureValidationEvaluationError(
                f"Final output differs from its Git anchor: {filename}"
            )
    expected_final_url = (
        "https://github.com/Atticus-glitch/variant-time-machine/commit/"
        f"{final_commit}"
    )
    if final_anchor.get("public_commit_url") != expected_final_url:
        raise FutureValidationEvaluationError(
            "Final-result Git anchor lacks its frozen public URL."
        )
    _verify_public_github_commit(final_commit)
    return {
        "status": "COMPLETE_FUTURE_VALIDATION",
        "final_test_evaluated": True,
        "official_model": False,
        "metrics": metrics,
    }
