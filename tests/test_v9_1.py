"""Fast safeguards for V9.1 data, selection, and final-test isolation."""

import copy
import csv
import gzip
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

import variant_time_machine.future_candidate_cohort as future_cohort_module
import variant_time_machine.future_validation_evaluator as future_evaluator_module
import variant_time_machine.future_validation_lock as future_lock_module
from variant_time_machine.final_validation import (
    FinalValidationError,
    final_validation_status,
)
from variant_time_machine.future_validation_evaluator import (
    FutureValidationEvaluationError,
)
from variant_time_machine.future_validation_lock import (
    EXPECTED_ARTIFACT_SHA256,
    FutureValidationLockError,
    future_validation_status,
    lock_payload_sha256,
    validate_future_answer_snapshot,
    validate_future_validation_lock,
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
    assert manifest["completion_gate"]["final_evaluator_implemented"] is True
    assert manifest["completion_gate"]["published_lock_git_commit_required"] is True
    assert manifest["future_validation_lock_path"] == (
        "outputs/final_validation/future_validation_lock.json"
    )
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


def test_future_validation_lock_authenticates_frozen_candidate_and_rules() -> None:
    lock = validate_future_validation_lock(ROOT)
    candidate = lock["v9_1_candidate"]
    assert lock["project_name"] == "Variant Time Machine"
    assert lock["final_validation_status"] == "SEALED_WAITING_FOR_FUTURE_DATA"
    assert lock["final_test_evaluated"] is False
    assert lock["current_git_commit_before_update"] == (
        "57abdd9a7a2ea08c36cfeb78dae8deb9ec669d1f"
    )
    assert lock["frozen_models"]["v8"]["status"] == "frozen"
    assert lock["frozen_models"]["original_v9"]["status"] == "frozen"
    assert lock["frozen_models"]["v9_1"]["status"] == (
        "strongest_internal_development_candidate"
    )
    assert lock["final_validation"] == {
        "earliest_acceptable_snapshot": "2027-01-01_or_later",
        "final_validation_complete": False,
        "independent_final_test": False,
        "official_final_model": False,
        "sealed_final_test_exists": False,
        "status": "not_run",
    }
    assert lock["opened_development_cohort"]["records"] == 1000
    assert lock["opened_development_cohort"]["opened"] is True
    assert candidate["artifact_sha256"] == EXPECTED_ARTIFACT_SHA256
    assert candidate["frozen_primary_threshold"] == 0.5
    assert candidate["primary_threshold_exact"] == "0.4999999999999998"
    assert candidate["safety_threshold"] == 0.37
    assert candidate["safety_threshold_report_only_exact"] == "0.3699999999999999"
    assert candidate["safety_threshold_use"] == "report-only"
    assert len(candidate["frozen_feature_list"]["ordered_features"]) == 64
    assert lock["future_candidate_cohort"]["future_outcome_labels_used"] is False
    assert lock["core_rules"]["predictions_sha256_required_before_labels"] is True
    assert len(lock["january_2027_checklist"]) == 16
    assert (
        lock["snapshot_policy"]["earliest_acceptable_future_outcome_snapshot"]
        == "2027-01-01"
    )
    status = future_validation_status(ROOT)
    assert status["future_validation_status"] == "SEALED"
    assert status["final_test_evaluated"] is False


def test_future_candidate_identity_canonicalization_is_executable_and_stable() -> None:
    assert future_cohort_module._canonical_variation_id("14026") == "14026"
    assert future_cohort_module._canonical_variation_id("014026") is None
    assert future_cohort_module._canonical_variation_id("14026.0") is None
    assert future_cohort_module._json_array(["TACR3-AS1", "TACR3", "TACR3"]) == (
        '["TACR3","TACR3-AS1"]'
    )
    identity = {
        "variation_id": "14026",
        "predictor_snapshot_date": "2026-07-02",
        "predictor_allele_ids": ["123"],
        "predictor_gene_tokens": ["TACR3", "TACR3-AS1"],
        "candidate_component_sha256": "a" * 64,
    }
    assert future_cohort_module._sha256_json(identity) == (
        "0447308c34de80163123f168d554f00eaa9fd3926f90842ea62ff274e16d30e9"
    )


def test_future_validation_lock_rejects_v9_1_artifact_hash_drift(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actual_sha256 = future_lock_module.sha256_file
    artifact = (ROOT / "outputs/v9_1_development/model.joblib").resolve()

    def changed_artifact(path: Path) -> str:
        if Path(path).resolve() == artifact:
            return "0" * 64
        return actual_sha256(path)

    monkeypatch.setattr(future_lock_module, "sha256_file", changed_artifact)
    with pytest.raises(FutureValidationLockError, match="artifact changed"):
        validate_future_validation_lock(ROOT)


def test_future_validation_lock_rejects_silent_model_metadata_drift(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actual_sha256 = future_lock_module.sha256_file
    registry = (ROOT / "outputs/model_registry/model_v9_1.json").resolve()

    def changed_registry(path: Path) -> str:
        if Path(path).resolve() == registry:
            return "f" * 64
        return actual_sha256(path)

    monkeypatch.setattr(future_lock_module, "sha256_file", changed_registry)
    with pytest.raises(FutureValidationLockError, match="registry file changed"):
        validate_future_validation_lock(ROOT)


def test_future_validation_lock_cannot_self_declare_completion() -> None:
    lock = copy.deepcopy(validate_future_validation_lock(ROOT))
    lock["final_test_evaluated"] = True
    lock["integrity"]["payload_sha256"] = lock_payload_sha256(lock)
    with pytest.raises(FutureValidationLockError, match="cannot claim"):
        validate_future_validation_lock(ROOT, lock)


def test_future_validation_lock_rejects_false_official_final_state() -> None:
    lock = copy.deepcopy(validate_future_validation_lock(ROOT))
    lock["final_validation"]["official_final_model"] = True
    lock["integrity"]["payload_sha256"] = lock_payload_sha256(lock)
    with pytest.raises(FutureValidationLockError, match="lock state changed"):
        validate_future_validation_lock(ROOT, lock)


def test_opened_snapshot_cannot_become_independent_final_test() -> None:
    lock = copy.deepcopy(validate_future_validation_lock(ROOT))
    lock["snapshot_policy"]["snapshots_already_accessed"][2][
        "independent_final_test_eligible"
    ] = True
    lock["integrity"]["payload_sha256"] = lock_payload_sha256(lock)
    with pytest.raises(FutureValidationLockError, match="opened snapshot"):
        validate_future_validation_lock(ROOT, lock)


@pytest.mark.parametrize("release_date", ["2026-07-03", "2026-12-31"])
def test_future_answer_snapshot_before_january_2027_is_rejected(
    release_date: str,
) -> None:
    lock = validate_future_validation_lock(ROOT)
    metadata = {
        "release_date": release_date,
        "official_clinvar_snapshot": True,
        "previously_accessed_by_project": False,
        "labels_loaded_before_prediction_commitment": False,
        "archive_sha256": "a" * 64,
    }
    with pytest.raises(FutureValidationLockError, match="January 2027 or later"):
        validate_future_answer_snapshot(lock, metadata)


def test_january_2027_answer_date_still_requires_unopened_official_data() -> None:
    lock = validate_future_validation_lock(ROOT)
    metadata = {
        "release_date": "2027-01-01",
        "official_clinvar_snapshot": True,
        "previously_accessed_by_project": True,
        "labels_loaded_before_prediction_commitment": False,
        "archive_sha256": "a" * 64,
    }
    with pytest.raises(FutureValidationLockError, match="already accessed"):
        validate_future_answer_snapshot(lock, metadata)


def test_future_answer_metadata_authenticates_the_actual_archive(
    tmp_path: Path,
) -> None:
    lock = validate_future_validation_lock(ROOT)
    archive = tmp_path / "variant_summary_2027-01.txt.gz"
    archive.write_bytes(b"synthetic archive bytes for integrity test only")
    sidecar = tmp_path / f"{archive.name}.metadata.json"
    sidecar.write_text(
        json.dumps(
            {
                "release_date": "2027-01-01",
                "source_url": (
                    "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/"
                    "tab_delimited/archive/variant_summary_2027-01.txt.gz"
                ),
                "checksum": sha256_file(archive),
                "size_bytes": archive.stat().st_size,
            }
        ),
        encoding="utf-8",
    )
    metadata = {
        "release_date": "2027-01-01",
        "official_clinvar_snapshot": True,
        "previously_accessed_by_project": False,
        "labels_loaded_before_prediction_commitment": False,
        "archive_sha256": sha256_file(archive),
        "source_url": (
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/archive/"
            "variant_summary_2027-01.txt.gz"
        ),
        "path": archive.name,
        "official_metadata_path": sidecar.name,
        "official_metadata_sha256": sha256_file(sidecar),
    }
    assert validate_future_answer_snapshot(lock, metadata, tmp_path).isoformat() == (
        "2027-01-01"
    )
    metadata["archive_sha256"] = "b" * 64
    with pytest.raises(FutureValidationLockError, match="does not authenticate"):
        validate_future_answer_snapshot(lock, metadata, tmp_path)


def test_future_prediction_commitment_accepts_real_sha1_git_anchor(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    relative = "outputs/final_validation/v9_1_prediction_commitment.json"
    commitment = tmp_path / relative
    commitment.parent.mkdir(parents=True)
    commitment.write_text('{"labels_loaded":false}\n', encoding="utf-8")
    subprocess.run(["git", "add", relative], cwd=tmp_path, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Future Lock Test",
            "-c",
            "user.email=future-lock@example.invalid",
            "commit",
            "-q",
            "-m",
            "Seal predictions",
        ],
        cwd=tmp_path,
        check=True,
    )
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert len(commit) == 40
    committed, committed_at = future_evaluator_module._git_committed_bytes(
        tmp_path, commit, relative
    )
    assert committed == commitment.read_bytes()
    assert committed_at.tzinfo is not None


def test_future_prediction_commitment_requires_public_github_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commit = "a" * 40
    lock_sha256 = "b" * 64
    predictions_sha256 = "c" * 64
    body = json.dumps(
        {
            "event": "variant_time_machine_pre_label_prediction_commitment",
            "future_validation_lock_sha256": lock_sha256,
            "git_commit": commit,
            "predictions_sha256": predictions_sha256,
        },
        separators=(",", ":"),
        sort_keys=True,
    )

    class Response:
        def __init__(self, payload: dict[str, object]) -> None:
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps(self.payload).encode()

    def public_response(request: object, **_kwargs: object) -> Response:
        url = request.full_url
        if "/commits/" in url:
            return Response({"sha": commit})
        return Response(
            {
                "commit_id": commit,
                "body": body,
                "user": {"login": "Atticus-glitch"},
                "created_at": "2026-08-11T01:00:00Z",
                "updated_at": "2026-08-11T01:00:00Z",
            }
        )

    monkeypatch.setattr(
        future_evaluator_module.urllib.request,
        "urlopen",
        public_response,
    )
    assert future_evaluator_module._verify_public_github_commit(commit) is None
    published = future_evaluator_module._verify_public_prediction_timestamp(
        {
            "git_commit": commit,
            "github_timestamp_api_url": (
                "https://api.github.com/repos/Atticus-glitch/"
                "variant-time-machine/comments/123"
            ),
        },
        {
            "future_validation_lock_sha256": lock_sha256,
            "predictions_sha256": predictions_sha256,
        },
    )
    assert published.isoformat() == "2026-08-11T01:00:00+00:00"


def test_future_evaluator_rejects_fabricated_recomputed_metrics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows = [
        {
            "component_hash": "a",
            "consequence": "synonymous",
            "v9_1_probability": 0.1,
            "v9_1_prediction": "moved_toward_benign",
            "actual_outcome": "moved_toward_benign",
        },
        {
            "component_hash": "b",
            "consequence": "missense",
            "v9_1_probability": 0.8,
            "v9_1_prediction": "moved_toward_pathogenic",
            "actual_outcome": "moved_toward_benign",
        },
        {
            "component_hash": "c",
            "consequence": "noncoding",
            "v9_1_probability": 0.2,
            "v9_1_prediction": "moved_toward_benign",
            "actual_outcome": "moved_toward_pathogenic",
        },
        {
            "component_hash": "d",
            "consequence": "loss_of_function",
            "v9_1_probability": 0.9,
            "v9_1_prediction": "moved_toward_pathogenic",
            "actual_outcome": "moved_toward_pathogenic",
        },
    ]
    reported = future_evaluator_module._direct_metric_bundle(rows)
    reported["bootstrap_intervals"] = {"test": [0.0, 1.0]}
    monkeypatch.setattr(
        future_evaluator_module,
        "_bootstrap_intervals",
        lambda _rows: {"test": [0.0, 1.0]},
    )
    future_evaluator_module._validate_recomputed_metrics(reported, rows)
    reported["accuracy"] = 0.99
    with pytest.raises(FutureValidationEvaluationError, match="accuracy"):
        future_evaluator_module._validate_recomputed_metrics(reported, rows)


def test_future_outcomes_are_derived_from_answer_archive_rows(
    tmp_path: Path,
) -> None:
    output = tmp_path / "outputs/final_validation"
    output.mkdir(parents=True)
    membership = output / "future_candidate_membership.csv"
    membership.write_text(
        "variation_id,predictor_snapshot_date,predictor_allele_ids,"
        "predictor_gene_tokens,candidate_component_sha256,"
        "predictor_identity_sha256\n"
        '14026,2026-07-02,"[""123""]","[""TACR3""]",'
        f"{'a' * 64},{'b' * 64}\n",
        encoding="utf-8",
    )
    archive = tmp_path / "answer.txt.gz"
    with gzip.open(archive, mode="wt", encoding="utf-8", newline="") as handle:
        handle.write(
            "VariationID\t#AlleleID\tClinicalSignificance\tOriginSimple\n"
            "14026\t123\tLikely pathogenic\tgermline\n"
        )
    destination = tmp_path / "future_labeled_outcomes.csv"
    future_evaluator_module._write_expected_labeled_outcomes(
        tmp_path, {"path": archive.name}, destination
    )
    with destination.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [
        {
            "variation_id": "14026",
            "component_hash": "a" * 64,
            "outcome_status": "evaluated",
            "actual_outcome": "moved_toward_pathogenic",
            "answer_classification": '["Likely pathogenic"]',
            "answer_allele_ids": '["123"]',
            "answer_origin_scope": '["germline"]',
            "exclusion_reason": "",
        }
    ]
