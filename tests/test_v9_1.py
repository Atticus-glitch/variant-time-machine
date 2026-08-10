"""Fast safeguards for V9.1 data, selection, and final-test isolation."""

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from variant_time_machine.final_validation import (
    FinalValidationError,
    final_validation_status,
)
from variant_time_machine.v8_presentation import sha256_file
from variant_time_machine.v9_1 import (
    V91Error,
    _feature_audit,
    _feature_sets,
    _rank_families,
    _thresholds,
    run_v9_1_development,
)
from variant_time_machine.v9_1_finalize import (
    EXPECTED_ELIGIBLE_PROTOCOL_SHA256,
    EXPECTED_ORIGINAL_V9_REGISTRY_SHA256,
    EXPECTED_V8_REGISTRY_SHA256,
    ORIGINAL_V91_FINALIZER_SHA256,
    _authenticate_trial,
    _eligible_protocol_hash,
)
from variant_time_machine.v9_original import build_original_v9_record

ROOT = Path(__file__).resolve().parents[1]


def _config() -> dict[str, object]:
    return json.loads((ROOT / "config/v9_1.json").read_text(encoding="utf-8"))


def test_original_v9_registry_freezes_opened_not_reviewed_evidence() -> None:
    recorded = json.loads(
        (ROOT / "outputs/model_registry/model_v9_original.json").read_text(
            encoding="utf-8"
        )
    )
    assert recorded == build_original_v9_record(ROOT)
    assert recorded["name"] == "V9 original reviewed-dataset model"
    assert recorded["scientific_name"] == "V9 original opened-V8 exploratory model"
    assert recorded["manual_review_dataset"]["completed_reviews"] == 0
    assert recorded["test_data"]["records"] == 0
    assert recorded["official_model"] is False


def test_v9_1_dataset_views_preserve_every_record_and_label() -> None:
    directory = ROOT / "data/processed/v9_1"
    manifest = json.loads(
        (directory / "v9_1_dataset_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["counts"] == {
        "all_eligible": 1000,
        "ambiguous": 1000,
        "clean_reviewed": 0,
        "excluded": 0,
        "strict_clean": 0,
    }
    assert manifest["labels_corrected"] == 0
    assert manifest["manual_review_completed"] == 0
    assert manifest["official_model_selection_allowed"] is False
    assert manifest["final_test_allowed"] is False
    for filename, expected in manifest["output_hashes"].items():
        assert sha256_file(directory / filename) == expected
    with (directory / "v9_1_all_eligible_dataset.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1000
    assert len({row["variation_id"] for row in rows}) == 1000
    assert all(
        row["dataset_outcome"] == row["original_automatic_outcome"] for row in rows
    )
    assert {row["v9_1_review_state"] for row in rows} == {"review_pending"}


def test_v9_1_feature_sets_are_allowlisted_and_gene_free() -> None:
    config = _config()
    feature_sets = _feature_sets(config)
    audit = _feature_audit(
        feature_sets,
        ROOT / "config/v9_1.json",
        ROOT / "data/processed/v9_1/v9_1_all_eligible_dataset.csv",
    )
    assert audit["status"] == "pass"
    assert audit["feature_count"] == 64
    assert audit["manual_review_features"] == 0
    assert audit["future_or_newer_features"] == 0
    assert audit["gene_identity"] == "ineligible_not_fit"
    assert (
        feature_sets["all_allowed_non_leaky"]
        == feature_sets["all_allowed_without_gene"]
    )


def test_threshold_selection_uses_only_supplied_validation_values() -> None:
    config = _config()
    targets = np.asarray([0, 0, 0, 1, 1, 1])
    probabilities = np.asarray([0.1, 0.2, 0.4, 0.3, 0.7, 0.9])
    groups = np.asarray(["a", "b", "c", "d", "e", "f"])
    primary, safety, score = _thresholds(targets, probabilities, groups, config)
    assert 0.1 <= primary <= 0.9
    assert 0.1 <= safety <= 0.9
    assert score == pytest.approx(5 / 6)
    assert config["final_test_available"] is False
    assert config["final_test_evaluated"] is False


def test_family_ranking_applies_close_tolerance_before_macro_f1() -> None:
    config = _config()
    metrics = {
        "random_forest": {
            "component_weighted_balanced_accuracy": 0.900,
            "macro_f1": 0.81,
            "pathogenic_recall": 0.90,
            "brier_score": 0.08,
        },
        "extra_trees": {
            "component_weighted_balanced_accuracy": 0.896,
            "macro_f1": 0.83,
            "pathogenic_recall": 0.89,
            "brier_score": 0.07,
        },
    }
    selected, trace = _rank_families(metrics, config)
    assert selected == "extra_trees"
    assert trace["close_families"] == ["random_forest", "extra_trees"]


def test_v9_1_runner_requires_persistent_output_or_publication() -> None:
    with pytest.raises(V91Error, match="output-dir"):
        run_v9_1_development(ROOT)


def test_current_eligible_protocol_matches_authenticated_trial_families() -> None:
    assert _eligible_protocol_hash(_config()) == EXPECTED_ELIGIBLE_PROTOCOL_SHA256


def test_finalizer_rejects_wrong_trial_config_before_using_metrics(
    tmp_path: Path,
) -> None:
    manifest = {
        "status": "v9_1_internal_development_complete",
        "official_v9_1_model": False,
        "final_test_evaluated": False,
        "config_sha256": "wrong",
        "output_hashes": {},
    }
    (tmp_path / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(V91Error, match="pinned manifest"):
        _authenticate_trial(tmp_path)


def test_published_v9_1_bundle_is_locked_and_hash_complete() -> None:
    output_dir = ROOT / "outputs/v9_1_development"
    manifest = json.loads((output_dir / "run_manifest.json").read_text())
    assert manifest["status"] == "v9_1_internal_development_complete_fully_nested"
    assert manifest["official_v9_1_model"] is False
    assert manifest["final_test_available"] is False
    assert manifest["final_test_evaluated"] is False
    assert manifest["validation_estimate"] == "nested_family_selection_procedure"
    assert manifest["outer_selected_family_counts"] == {
        "extra_trees": 800,
        "random_forest": 200,
    }
    for filename, expected_hash in manifest["output_hashes"].items():
        assert sha256_file(output_dir / filename) == expected_hash


def test_published_v9_1_metrics_and_claim_locks_are_consistent() -> None:
    output_dir = ROOT / "outputs/v9_1_development"
    with (output_dir / "candidate_models.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        candidates = {row["candidate"]: row for row in csv.DictReader(handle)}
    selected = candidates["nested_family_selection_procedure"]
    assert selected["status"] == "selected_internal_validation_procedure"
    assert float(selected["component_weighted_balanced_accuracy"]) == pytest.approx(
        0.8938749515640781
    )
    assert float(selected["accuracy"]) == pytest.approx(0.875)
    assert candidates["small_mlp"]["status"] == "invalid_protocol_mismatch_not_ranked"
    assert candidates["small_mlp"]["selected"] == "False"

    bootstrap = json.loads((output_dir / "bootstrap_intervals.json").read_text())
    for reference in ("original_v9", "frozen_v8"):
        lower, upper = bootstrap[
            "selected_v9_1_paired_component_weighted_balanced_accuracy_difference"
        ][reference]
        assert lower < 0 < upper

    registry = json.loads((output_dir / "model_registry.json").read_text())
    assert registry["official_v9_1_model"] is False
    assert registry["final_test_evaluated"] is False
    assert registry["comparison_to_v8"]["fairly_beat_v8"] is False
    assert (
        sha256_file(ROOT / registry["artifact"]["path"])
        == registry["artifact"]["sha256"]
    )


def test_published_v9_1_oof_and_calibration_schemas_are_complete() -> None:
    output_dir = ROOT / "outputs/v9_1_development"
    with (output_dir / "oof_predictions.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1000
    assert len({row["variation_id"] for row in rows}) == 1000
    assert sum(row["v9_1_correct"] == "True" for row in rows) == 875
    assert {row["v9_1_outer_selected_family"] for row in rows} == {
        "extra_trees",
        "random_forest",
    }

    with (output_dir / "calibration.csv").open(encoding="utf-8", newline="") as handle:
        calibration = list(csv.DictReader(handle))
    assert calibration
    assert {row["evidence_generation"] for row in calibration} == {
        "authenticated_family_trial",
        "fully_nested_selection_procedure",
    }


def test_v8_and_original_v9_registry_bytes_remain_frozen() -> None:
    registry_dir = ROOT / "outputs/model_registry"
    assert sha256_file(registry_dir / "model_v8.json") == EXPECTED_V8_REGISTRY_SHA256
    assert (
        sha256_file(registry_dir / "model_v9_original.json")
        == EXPECTED_ORIGINAL_V9_REGISTRY_SHA256
    )


def test_v9_1_registry_has_explicit_candidate_and_claim_locks() -> None:
    registry_dir = ROOT / "outputs/model_registry"
    published = registry_dir / "model_v9_1.json"
    bundled = ROOT / "outputs/v9_1_development/model_registry.json"
    assert published.read_bytes() == bundled.read_bytes()
    registry = json.loads(published.read_text(encoding="utf-8"))
    assert registry["status"] == "internal_development_candidate"
    assert registry["official_model"] is False
    assert registry["independent_final_test"] is False
    assert registry["final_test_evaluated"] is False
    assert registry["labels_previously_opened"] is True
    assert registry["can_use_for_final_claim"] is False
    assert registry["medical_or_clinical_use"] is False
    assert registry["no_clear_superiority"] is True
    assert registry["selected_families_per_outer_fold"] == {
        "extra_trees": 800,
        "random_forest": 200,
    }
    assert registry["selected_family_outer_fold_counts"] == {
        "extra_trees": 4,
        "random_forest": 1,
    }
    assert "records" in registry["selected_families_per_outer_fold_unit"]


def test_v9_1_registry_reported_metrics_and_intervals_match() -> None:
    registry = json.loads((ROOT / "outputs/model_registry/model_v9_1.json").read_text())
    assert registry["reported_metrics"] == {
        "accuracy": 0.875,
        "balanced_accuracy": 0.8838,
        "benign_recall": 0.8698,
        "brier_score": 0.0736,
        "component_weighted_balanced_accuracy": 0.8939,
        "false_negatives": 19,
        "false_positives": 106,
        "macro_f1": 0.8233,
        "pathogenic_recall": 0.8978,
        "true_negatives": 708,
        "true_positives": 167,
    }
    assert registry["reported_bootstrap_intervals_95_percent"] == {
        "accuracy": [0.8491, 0.8998],
        "benign_recall": [0.8396, 0.8989],
        "component_weighted_balanced_accuracy": [0.8656, 0.9192],
        "macro_f1": [0.7855, 0.8582],
        "pathogenic_recall": [0.8503, 0.9405],
    }
    paired = registry["reported_paired_intervals"]
    assert paired["v9_1_minus_original_v9"] == [-0.0043, 0.0464]
    assert paired["v9_1_minus_frozen_v8"] == [-0.0123, 0.0378]
    assert all(lower < 0 < upper for lower, upper in paired.values())


def test_v8_v9_1_error_tradeoff_is_recorded_exactly() -> None:
    v8 = json.loads((ROOT / "outputs/model_registry/model_v8.json").read_text())
    v9_1 = json.loads((ROOT / "outputs/model_registry/model_v9_1.json").read_text())
    assert v8["confusion_matrix"]["actual_pathogenic"]["predicted_benign"] == 31
    assert v8["confusion_matrix"]["actual_benign"]["predicted_pathogenic"] == 74
    assert v9_1["reported_metrics"]["false_negatives"] == 19
    assert v9_1["reported_metrics"]["false_positives"] == 106
    assert 31 - 19 == 12


def test_candidate_manifest_and_pending_final_validation_gate() -> None:
    manifest = json.loads(
        (ROOT / "outputs/final_validation/v9_1_candidate_manifest.json").read_text()
    )
    assert manifest["status"] == "frozen_candidate_pending_final_validation"
    assert manifest["artifact_sha256"] == sha256_file(ROOT / manifest["artifact_path"])
    threshold_selection = json.loads(
        (ROOT / "outputs/v9_1_development/threshold_selection.json").read_text()
    )["full_development_selection"]
    assert manifest["threshold"] == threshold_selection["threshold"]
    assert manifest["reported_threshold"] == 0.5
    assert (
        manifest["safety_threshold"]
        == threshold_selection["safety_threshold_report_only"]
    )
    assert manifest["reported_safety_threshold"] == 0.37
    assert manifest["final_test_evaluated"] is False
    for item in manifest["frozen_file_hashes"].values():
        assert sha256_file(ROOT / item["path"]) == item["sha256"]
    status = final_validation_status(ROOT)
    assert status["status"] == "pending_no_unopened_test"
    assert status["final_test_evaluated"] is False


def test_final_validation_cannot_complete_without_outputs(tmp_path: Path) -> None:
    output_dir = tmp_path / "outputs/final_validation"
    artifact = tmp_path / "model.joblib"
    output_dir.mkdir(parents=True)
    artifact.write_bytes(b"frozen candidate")
    manifest = {
        "artifact_path": "model.joblib",
        "artifact_sha256": sha256_file(artifact),
        "final_test_evaluated": True,
        "official_model": False,
    }
    (output_dir / "v9_1_candidate_manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    with pytest.raises(FinalValidationError, match="cannot be complete"):
        final_validation_status(tmp_path)


def test_final_validation_rejects_self_asserted_post_label_hash(tmp_path: Path) -> None:
    output_dir = tmp_path / "outputs/final_validation"
    artifact = tmp_path / "model.joblib"
    output_dir.mkdir(parents=True)
    artifact.write_bytes(b"frozen candidate")
    (output_dir / "v9_1_final_predictions.csv").write_text(
        "variation_id,component_hash,v9_1_probability,v9_1_prediction\n"
        "1,component,0.8,moved_toward_pathogenic\n",
        encoding="utf-8",
    )
    (output_dir / "v9_1_final_metrics.json").write_text("{}\n", encoding="utf-8")
    (output_dir / "v9_1_final_report.md").write_text(
        "# Fabricated report\n", encoding="utf-8"
    )
    (output_dir / "v9_1_candidate_manifest.json").write_text(
        json.dumps(
            {
                "artifact_path": "model.joblib",
                "artifact_sha256": sha256_file(artifact),
                "final_test_evaluated": True,
                "official_model": False,
                "threshold": 0.5,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(FinalValidationError, match="before-label commitment"):
        final_validation_status(tmp_path)


def test_final_validation_reports_and_figures_exist_without_fake_metrics() -> None:
    for path in (
        "research/final-validation-data-plan.md",
        "research/sealed-final-test-protocol.md",
        "research/no-sealed-final-test-yet.md",
        "research/strongest-truthful-claim.md",
    ):
        assert (ROOT / path).is_file()
    output_dir = ROOT / "outputs/final_validation"
    assert not (output_dir / "v9_1_final_predictions.csv").exists()
    assert not (output_dir / "v9_1_final_metrics.json").exists()
    assert not (output_dir / "v9_1_final_report.md").exists()
    expected_figures = {
        "v9_1_v8_confusion_matrices.png",
        "v9_1_false_negatives.png",
        "v9_1_false_positives.png",
        "v9_1_feature_ablation.png",
        "v9_1_bootstrap_intervals.png",
        "v9_1_model_version_timeline.png",
        "v9_1_development_vs_final_status.png",
    }
    assert all(
        (ROOT / "outputs/figures" / filename).stat().st_size > 10_000
        for filename in expected_figures
    )
    figure_manifest = json.loads(
        (ROOT / "outputs/figures/v9_1_figure_manifest.json").read_text()
    )
    assert set(figure_manifest["figure_hashes"]) == expected_figures
    for filename, expected_hash in figure_manifest["figure_hashes"].items():
        assert sha256_file(ROOT / "outputs/figures" / filename) == expected_hash


def test_v9_1_manifest_preserves_training_and_metadata_provenance() -> None:
    manifest = json.loads(
        (ROOT / "outputs/v9_1_development/run_manifest.json").read_text()
    )
    assert (
        manifest["implementation_hashes"]["src/variant_time_machine/v9_1_finalize.py"]
        == ORIGINAL_V91_FINALIZER_SHA256
    )
    for relative, expected_hash in manifest[
        "metadata_update_implementation_hashes"
    ].items():
        assert sha256_file(ROOT / relative) == expected_hash
    assert (ROOT / "outputs/v9_1_development/run_manifest.json").read_bytes() == (
        ROOT / "outputs/evaluations/v9_1_run_manifest.json"
    ).read_bytes()
