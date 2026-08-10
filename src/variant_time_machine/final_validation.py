"""Scientific lock checks for future sealed V9.1 final validation."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from variant_time_machine.v8_presentation import sha256_file

PENDING_HEADLINE = (
    "Final validation pending — no unopened final test set available yet."
)
# These are intentionally unset until a prediction commitment is pushed before labels.
PINNED_PREDICTION_COMMITMENT_SHA256: str | None = None
PINNED_PRE_LABEL_GIT_COMMIT: str | None = None
PREDICTIONS_FILENAME = "v9_1_final_predictions.csv"
COMMITMENT_FILENAME = "v9_1_prediction_commitment.json"
REQUIRED_FINAL_OUTPUTS = (
    PREDICTIONS_FILENAME,
    "v9_1_final_metrics.json",
    "v9_1_final_report.md",
)
REQUIRED_PREDICTION_COLUMNS = {
    "variation_id",
    "component_hash",
    "v9_1_probability",
    "v9_1_prediction",
}
REQUIRED_COMMITMENT_FIELDS = {
    "schema_version",
    "created_at_utc_before_labels",
    "predictor_snapshot_date",
    "predictor_snapshot_sha256",
    "candidate_membership_sha256",
    "unlabeled_features_sha256",
    "prior_exclusion_ledger_sha256",
    "predictions_sha256",
    "prediction_rows",
    "prediction_columns",
    "artifact_sha256",
    "threshold_exact",
    "evaluator_sha256",
    "pre_label_git_commit",
    "labels_loaded",
}
REQUIRED_FINAL_METRICS = {
    "test_size",
    "class_distribution",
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
    "majority_baseline",
    "consequence_only_baseline",
    "prediction_sha256_before_labels",
    "candidate_membership_sha256",
    "predictor_snapshot_date",
    "answer_snapshot_date",
    "answer_snapshot_sha256",
    "evaluated_at_utc",
    "exclusions",
    "one_time_evaluation_integrity_passed",
    "predictions_frozen_before_labels",
}


class FinalValidationError(RuntimeError):
    """Raised when final-validation files violate the completion gate."""


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise FinalValidationError(f"Expected a JSON object: {path}")
    return value


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")
        temporary = Path(handle.name)
    os.replace(temporary, path)


def candidate_manifest_payload(root: Path) -> dict[str, Any]:
    """Build the reproducible frozen-candidate manifest from authenticated files."""
    development = root / "outputs/v9_1_development"
    threshold_selection = _load_json(development / "threshold_selection.json")
    selection = threshold_selection["full_development_selection"]
    frozen_files = {
        "feature_list": "outputs/leakage_audits/v9_1_feature_audit.json",
        "preprocessing": "src/variant_time_machine/ai_temporal_v8.py",
        "model_registry": "outputs/model_registry/model_v9_1.json",
        "threshold_selection": "outputs/v9_1_development/threshold_selection.json",
        "sealed_protocol": "research/sealed-final-test-protocol.md",
        "completion_validator": "src/variant_time_machine/final_validation.py",
    }
    return {
        "schema_version": 2,
        "candidate_model_name": "V9.1",
        "artifact_path": "outputs/v9_1_development/model.joblib",
        "artifact_sha256": sha256_file(development / "model.joblib"),
        "threshold": selection["threshold"],
        "reported_threshold": 0.5,
        "safety_threshold": selection["safety_threshold_report_only"],
        "reported_safety_threshold": 0.37,
        "safety_threshold_use": "report-only",
        "feature_list_path": frozen_files["feature_list"],
        "preprocessing_path": frozen_files["preprocessing"],
        "model_registry_path": frozen_files["model_registry"],
        "status": "frozen_candidate_pending_final_validation",
        "final_test_evaluated": False,
        "official_model": False,
        "labels_previously_opened_for_development": True,
        "allowed_use": "candidate for future sealed validation",
        "not_allowed_use": [
            "clinical prediction",
            "final claim",
            "medical interpretation",
        ],
        "frozen_file_hashes": {
            name: {
                "path": relative,
                "sha256": sha256_file(root / relative),
            }
            for name, relative in frozen_files.items()
        },
        "prediction_commitment_path": (
            f"outputs/final_validation/{COMMITMENT_FILENAME}"
        ),
        "completion_gate": {
            "prediction_commitment_required_before_labels": True,
            "candidate_membership_hash_required": True,
            "unlabeled_features_hash_required": True,
            "prior_exclusion_ledger_hash_required": True,
            "final_metrics_required": True,
            "final_evaluator_implemented": False,
            "externally_pinned_prediction_commitment_required": True,
            "one_evaluation_only": True,
            "protocol_path": "research/sealed-final-test-protocol.md",
        },
    }


def freeze_candidate_manifest(root: Path) -> dict[str, Any]:
    """Write an idempotent candidate manifest without creating final-test outputs."""
    manifest = candidate_manifest_payload(root)
    _write_json(
        root / "outputs/final_validation/v9_1_candidate_manifest.json", manifest
    )
    return manifest


def _validate_frozen_candidate(root: Path, manifest: dict[str, Any]) -> None:
    artifact_path = root / manifest["artifact_path"]
    if sha256_file(artifact_path) != manifest["artifact_sha256"]:
        raise FinalValidationError("The frozen V9.1 candidate artifact changed.")
    for item in manifest.get("frozen_file_hashes", {}).values():
        if sha256_file(root / item["path"]) != item["sha256"]:
            raise FinalValidationError(
                f"Frozen candidate input changed: {item['path']}"
            )


def _validate_prediction_commitment(
    output_dir: Path, manifest: dict[str, Any]
) -> dict[str, Any]:
    commitment_path = output_dir / COMMITMENT_FILENAME
    predictions_path = output_dir / PREDICTIONS_FILENAME
    if (
        PINNED_PREDICTION_COMMITMENT_SHA256 is None
        or PINNED_PRE_LABEL_GIT_COMMIT is None
    ):
        raise FinalValidationError(
            "No externally pinned before-label commitment exists; final validation "
            "is disabled."
        )
    if not commitment_path.is_file() or not predictions_path.is_file():
        raise FinalValidationError(
            "Predictions require an independent before-label commitment."
        )
    commitment = _load_json(commitment_path)
    if sha256_file(commitment_path) != PINNED_PREDICTION_COMMITMENT_SHA256:
        raise FinalValidationError(
            "Prediction commitment does not match the pinned hash."
        )
    missing = sorted(REQUIRED_COMMITMENT_FIELDS - set(commitment))
    if missing:
        raise FinalValidationError(
            "Prediction commitment is incomplete: " + ", ".join(missing)
        )
    if commitment["labels_loaded"] is not False:
        raise FinalValidationError("Prediction commitment was not made before labels.")
    if commitment["pre_label_git_commit"] != PINNED_PRE_LABEL_GIT_COMMIT:
        raise FinalValidationError(
            "Prediction commitment is not bound to the pinned commit."
        )
    if commitment["artifact_sha256"] != manifest["artifact_sha256"]:
        raise FinalValidationError("Prediction commitment used a different artifact.")
    if commitment["threshold_exact"] != manifest["threshold"]:
        raise FinalValidationError("Prediction commitment used a different threshold.")
    if sha256_file(predictions_path) != commitment["predictions_sha256"]:
        raise FinalValidationError("Predictions changed after the before-label seal.")
    with predictions_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        rows = list(reader)
    if not REQUIRED_PREDICTION_COLUMNS.issubset(columns):
        raise FinalValidationError("Sealed prediction schema is incomplete.")
    if set(commitment["prediction_columns"]) != columns:
        raise FinalValidationError("Prediction columns differ from the commitment.")
    if len(rows) != int(commitment["prediction_rows"]):
        raise FinalValidationError("Prediction row count differs from the commitment.")
    if len({row["variation_id"] for row in rows}) != len(rows):
        raise FinalValidationError(
            "Sealed predictions contain duplicate Variation IDs."
        )
    return commitment


def final_validation_status(root: Path) -> dict[str, Any]:
    """Return pending status or validate every requirement for completion."""
    output_dir = root / "outputs/final_validation"
    manifest = _load_json(output_dir / "v9_1_candidate_manifest.json")
    _validate_frozen_candidate(root, manifest)

    completed = manifest.get("final_test_evaluated") is True
    predictions_exist = (output_dir / PREDICTIONS_FILENAME).is_file()
    metrics_exist = (output_dir / "v9_1_final_metrics.json").is_file()
    report_exists = (output_dir / "v9_1_final_report.md").is_file()
    if not completed:
        if metrics_exist or report_exists:
            raise FinalValidationError(
                "Final metrics/report exist while the candidate remains pending."
            )
        if predictions_exist:
            _validate_prediction_commitment(output_dir, manifest)
            return {
                "status": "predictions_sealed_waiting_for_labels",
                "headline": "Predictions sealed; unopened later labels still pending.",
                "final_test_evaluated": False,
                "official_model": False,
                "next_required_action": (
                    "Preserve the seal and obtain the predeclared later snapshot once."
                ),
            }
        return {
            "status": "pending_no_unopened_test",
            "headline": PENDING_HEADLINE,
            "final_test_evaluated": False,
            "official_model": False,
            "next_required_action": (
                "Freeze predictor-only July 2026 candidates and predictions, then "
                "wait for a genuinely later unopened ClinVar snapshot."
            ),
        }

    missing_outputs = [
        filename
        for filename in REQUIRED_FINAL_OUTPUTS
        if not (output_dir / filename).is_file()
    ]
    if missing_outputs:
        raise FinalValidationError(
            "Final validation cannot be complete without: " + ", ".join(missing_outputs)
        )
    commitment = _validate_prediction_commitment(output_dir, manifest)
    metrics = _load_json(output_dir / "v9_1_final_metrics.json")
    missing_metrics = sorted(REQUIRED_FINAL_METRICS - set(metrics))
    if missing_metrics:
        raise FinalValidationError(
            "Final validation metrics are incomplete: " + ", ".join(missing_metrics)
        )
    if metrics["prediction_sha256_before_labels"] != commitment["predictions_sha256"]:
        raise FinalValidationError("Metrics do not use the sealed prediction file.")
    if (
        metrics["candidate_membership_sha256"]
        != commitment["candidate_membership_sha256"]
    ):
        raise FinalValidationError("Metrics use a different candidate membership.")
    if metrics["predictor_snapshot_date"] != commitment["predictor_snapshot_date"]:
        raise FinalValidationError("Metrics use a different predictor snapshot.")
    if metrics["answer_snapshot_date"] <= metrics["predictor_snapshot_date"]:
        raise FinalValidationError("Answer snapshot is not later than predictor data.")
    if metrics["test_size"] != commitment["prediction_rows"]:
        raise FinalValidationError("Metrics test size differs from sealed predictions.")
    if metrics["one_time_evaluation_integrity_passed"] is not True:
        raise FinalValidationError("One-time evaluation integrity did not pass.")
    if metrics["predictions_frozen_before_labels"] is not True:
        raise FinalValidationError("Predictions were not frozen before labels.")
    if datetime.fromisoformat(metrics["evaluated_at_utc"]) <= datetime.fromisoformat(
        commitment["created_at_utc_before_labels"]
    ):
        raise FinalValidationError(
            "Evaluation time does not follow the prediction seal."
        )
    report = (output_dir / "v9_1_final_report.md").read_text(encoding="utf-8")
    if len(report.strip()) < 200 or "not clinical validation" not in report.casefold():
        raise FinalValidationError("Final report is incomplete or lacks its boundary.")
    return {
        "status": "complete",
        "headline": "Sealed final validation complete.",
        "final_test_evaluated": True,
        "official_model": bool(manifest.get("official_model", False)),
        "metrics": metrics,
    }
