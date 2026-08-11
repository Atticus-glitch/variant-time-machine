"""Immutable safeguards for a future prospective-style V9.1 validation."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Any

from variant_time_machine.future_validation_evaluator import future_completion_status
from variant_time_machine.v8_presentation import sha256_file

LOCK_PATH = "outputs/final_validation/future_validation_lock.json"
LOCK_STATUS = "SEALED_WAITING_FOR_FUTURE_DATA"
DASHBOARD_STATUS = "SEALED"
MINIMUM_ANSWER_SNAPSHOT_DATE = date(2027, 1, 1)
PREDICTOR_SNAPSHOT_DATE = date(2026, 7, 2)
EXPECTED_BASE_GIT_COMMIT = "57abdd9a7a2ea08c36cfeb78dae8deb9ec669d1f"
EXPECTED_ARTIFACT_SHA256 = (
    "0d7a19a6289041daf79e56e7e407aa735d691742f01537ef64efbcb937533c13"
)
EXPECTED_V8_REGISTRY_SHA256 = (
    "999bfb8b7823085f50958a21e2212a0e2f914d5586c2295139ed8624aa68998a"
)
EXPECTED_ORIGINAL_V9_REGISTRY_SHA256 = (
    "d01c8089e972ff37f4f9ca0134213261b83fc69f82dee3be2df18d8485a689db"
)
EXPECTED_V91_REGISTRY_SHA256 = (
    "c65cb451b114304744768d03a39bb2d299773a7aeb3953b7e1fe5705b69e2625"
)
EXPECTED_PRIMARY_THRESHOLD = Decimal("0.4999999999999998")
EXPECTED_SAFETY_THRESHOLD = Decimal("0.3699999999999999")
FUTURE_VALIDATION_MESSAGE = (
    "V9.1 is frozen as an internal-development candidate. No independent final "
    "validation has been completed. The project is waiting for a genuinely "
    "unopened January 2027-or-later ClinVar snapshot. Do not use the opened "
    "1,000-record development cohort as final validation. Predictions must be "
    "saved and hashed before future labels are opened."
)
CONTAMINATION_WARNING = (
    "Changing the model after inspecting future labels invalidates the sealed test."
)
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


class FutureValidationLockError(RuntimeError):
    """Raised when the future-validation lock is missing or inconsistent."""


@lru_cache(maxsize=32)
def _sha256_at_stat(
    path: str, size: int, modified_ns: int, changed_ns: int, inode: int
) -> str:
    """Avoid repeatedly hashing multi-gigabyte frozen local provenance files."""
    del size, modified_ns, changed_ns, inode
    return sha256_file(Path(path))


def _cached_sha256(path: Path) -> str:
    stat = path.stat()
    return _sha256_at_stat(
        str(path.resolve()),
        stat.st_size,
        stat.st_mtime_ns,
        stat.st_ctime_ns,
        stat.st_ino,
    )


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise FutureValidationLockError(f"Expected a JSON object: {path}")
    return value


def _canonical_payload_sha256(lock: dict[str, Any]) -> str:
    """Hash the canonical lock payload without its self-reported digest."""
    value = copy.deepcopy(lock)
    integrity = value.get("integrity")
    if not isinstance(integrity, dict):
        raise FutureValidationLockError("Future-validation integrity block is missing.")
    integrity.pop("payload_sha256", None)
    canonical = json.dumps(
        value, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    ).encode("ascii")
    return hashlib.sha256(canonical).hexdigest()


def lock_payload_sha256(lock: dict[str, Any]) -> str:
    """Return the reproducible payload digest used by the lock file."""
    return _canonical_payload_sha256(lock)


def _parse_canonical_date(value: object, field: str) -> date:
    if not isinstance(value, str):
        raise FutureValidationLockError(f"{field} must be a YYYY-MM-DD string.")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise FutureValidationLockError(f"{field} is not a valid date.") from exc
    if parsed.isoformat() != value:
        raise FutureValidationLockError(f"{field} is not a canonical YYYY-MM-DD date.")
    return parsed


def _parse_utc_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise FutureValidationLockError(f"{field} must be a UTC timestamp.")
    try:
        return datetime.fromisoformat(value.removesuffix("Z") + "+00:00")
    except ValueError as exc:
        raise FutureValidationLockError(f"{field} is not a valid timestamp.") from exc


def _exact_decimal(value: object, expected: Decimal, field: str) -> None:
    if not isinstance(value, str):
        raise FutureValidationLockError(f"{field} must be an exact decimal string.")
    try:
        actual = Decimal(value)
    except InvalidOperation as exc:
        raise FutureValidationLockError(f"{field} is not a decimal.") from exc
    if actual != expected or value != str(expected):
        raise FutureValidationLockError(f"{field} changed from its frozen value.")


def _safe_project_path(root: Path, relative: object) -> Path:
    if not isinstance(relative, str):
        raise FutureValidationLockError("A lock path is not text.")
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise FutureValidationLockError(
            f"Lock path escapes the project: {relative}"
        ) from exc
    return candidate


def validate_future_validation_lock(
    root: Path, lock: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Authenticate the static lock and every tracked scientific input it names."""
    root = Path(root).resolve()
    value = lock or _load_json(root / LOCK_PATH)
    if value.get("schema_version") != 1:
        raise FutureValidationLockError("Unsupported future-validation lock schema.")
    if value.get("lock_id") != "v9_1_future_validation_lock":
        raise FutureValidationLockError("Future-validation lock identity changed.")
    if value.get("project_name") != "Variant Time Machine":
        raise FutureValidationLockError("Future-validation project identity changed.")
    created = _parse_utc_timestamp(value.get("lock_created_at_utc"), "lock created")
    updated = _parse_utc_timestamp(value.get("lock_updated_at_utc"), "lock updated")
    if updated < created:
        raise FutureValidationLockError("Lock update predates lock creation.")
    if value.get("final_validation_status") != LOCK_STATUS:
        raise FutureValidationLockError("Future-validation status is not sealed.")
    if value.get("final_test_evaluated") is not False:
        raise FutureValidationLockError("The lock cannot claim a completed final test.")
    if value.get("current_git_commit") != EXPECTED_BASE_GIT_COMMIT:
        raise FutureValidationLockError("The lock is not anchored to commit 57abdd9.")
    if value.get("current_git_commit_before_update") != EXPECTED_BASE_GIT_COMMIT:
        raise FutureValidationLockError("The pre-update Git anchor changed.")

    frozen_models = value.get("frozen_models")
    expected_models = {
        "v8": (
            "outputs/model_registry/model_v8.json",
            EXPECTED_V8_REGISTRY_SHA256,
            "frozen",
        ),
        "original_v9": (
            "outputs/model_registry/model_v9_original.json",
            EXPECTED_ORIGINAL_V9_REGISTRY_SHA256,
            "frozen",
        ),
        "v9_1": (
            "outputs/model_registry/model_v9_1.json",
            EXPECTED_V91_REGISTRY_SHA256,
            "strongest_internal_development_candidate",
        ),
    }
    if not isinstance(frozen_models, dict):
        raise FutureValidationLockError("Frozen model registry anchors are missing.")
    for model_id, (path, digest, status) in expected_models.items():
        model = frozen_models.get(model_id)
        if not isinstance(model, dict) or (
            model.get("registry_path"),
            model.get("registry_sha256"),
            model.get("status"),
        ) != (path, digest, status):
            raise FutureValidationLockError(
                f"Frozen model registry anchor changed: {model_id}"
            )
        if sha256_file(root / path) != digest:
            raise FutureValidationLockError(
                f"Frozen model registry file changed: {model_id}"
            )

    integrity = value.get("integrity")
    if not isinstance(integrity, dict):
        raise FutureValidationLockError("Future-validation integrity block is missing.")
    recorded_payload_hash = integrity.get("payload_sha256")
    if not isinstance(recorded_payload_hash, str) or not SHA256_PATTERN.fullmatch(
        recorded_payload_hash
    ):
        raise FutureValidationLockError("Lock payload SHA-256 is invalid.")
    if _canonical_payload_sha256(value) != recorded_payload_hash:
        raise FutureValidationLockError("Future-validation lock payload changed.")

    candidate = value.get("v9_1_candidate")
    if not isinstance(candidate, dict):
        raise FutureValidationLockError("Frozen V9.1 candidate identity is missing.")
    if candidate.get("artifact_sha256") != EXPECTED_ARTIFACT_SHA256:
        raise FutureValidationLockError("The frozen V9.1 artifact hash changed.")
    if (
        candidate.get("candidate_manifest_path")
        != "outputs/final_validation/v9_1_candidate_manifest.json"
        or candidate.get("candidate_manifest_sha256")
        != "a65a5af47489a4ffd6555e8a418d7bf8f7e046602db91cd7c559c8d1be06cb8c"
    ):
        raise FutureValidationLockError("The V9.1 candidate manifest anchor changed.")
    artifact = _safe_project_path(root, candidate.get("artifact_path"))
    if not artifact.is_file() or sha256_file(artifact) != EXPECTED_ARTIFACT_SHA256:
        raise FutureValidationLockError("The frozen V9.1 artifact changed.")
    _exact_decimal(
        candidate.get("primary_threshold_exact"),
        EXPECTED_PRIMARY_THRESHOLD,
        "primary_threshold_exact",
    )
    _exact_decimal(
        candidate.get("safety_threshold_report_only_exact"),
        EXPECTED_SAFETY_THRESHOLD,
        "safety_threshold_report_only_exact",
    )
    if candidate.get("frozen_primary_threshold") != 0.5:
        raise FutureValidationLockError("The reported primary threshold changed.")
    if candidate.get("safety_threshold") != 0.37:
        raise FutureValidationLockError("The reported safety threshold changed.")
    if candidate.get("safety_threshold_use") != "report-only":
        raise FutureValidationLockError("The safety threshold use changed.")

    opened_cohort = value.get("opened_development_cohort")
    if not isinstance(opened_cohort, dict) or (
        opened_cohort.get("records") != 1000
        or opened_cohort.get("opened") is not True
        or opened_cohort.get("independent_final_test_eligible") is not False
    ):
        raise FutureValidationLockError("Opened development-cohort boundary changed.")
    final_validation = value.get("final_validation")
    if not isinstance(final_validation, dict) or (
        final_validation.get("status") != "not_run"
        or final_validation.get("final_validation_complete") is not False
        or final_validation.get("official_final_model") is not False
        or final_validation.get("independent_final_test") is not False
        or final_validation.get("sealed_final_test_exists") is not False
    ):
        raise FutureValidationLockError("Final-validation lock state changed.")
    if final_validation.get("earliest_acceptable_snapshot") != "2027-01-01_or_later":
        raise FutureValidationLockError("Final-validation date boundary changed.")
    forbidden = value.get("forbidden_final_test_sources")
    expected_forbidden = {
        "already_opened_2022_snapshot",
        "already_opened_2024_snapshot",
        "already_opened_july_2026_snapshot",
        "already_opened_1000_record_development_cohort",
    }
    if not isinstance(forbidden, list) or set(forbidden) != expected_forbidden:
        raise FutureValidationLockError("Forbidden final-test sources changed.")
    core_rules = value.get("core_rules")
    if not isinstance(core_rules, dict) or (
        core_rules.get("predictions_saved_before_future_labels_opened") is not True
        or core_rules.get("predictions_sha256_required_before_labels") is not True
        or core_rules.get("prediction_hash_timestamp_required_before_labels")
        is not True
    ):
        raise FutureValidationLockError("Before-label prediction rules changed.")
    clinical = value.get("clinical_use_status")
    if clinical != {
        "medical_advice": False,
        "diagnostic_use": False,
        "patient_decision_making": False,
    }:
        raise FutureValidationLockError("Clinical-use boundary changed.")
    checklist = value.get("january_2027_checklist")
    if not isinstance(checklist, list) or len(checklist) != 16:
        raise FutureValidationLockError("January validation checklist is incomplete.")
    if "hash predictions" not in checklist[8].casefold() or (
        "only then" not in checklist[10].casefold()
    ):
        raise FutureValidationLockError(
            "Prediction-before-label checklist order changed."
        )

    policy = value.get("snapshot_policy")
    if not isinstance(policy, dict):
        raise FutureValidationLockError("Snapshot policy is missing.")
    minimum = _parse_canonical_date(
        policy.get("earliest_acceptable_future_outcome_snapshot"),
        "earliest_acceptable_future_outcome_snapshot",
    )
    if minimum != MINIMUM_ANSWER_SNAPSHOT_DATE:
        raise FutureValidationLockError("The minimum answer snapshot date changed.")
    accessed = policy.get("snapshots_already_accessed")
    if not isinstance(accessed, list):
        raise FutureValidationLockError("Accessed-snapshot ledger is missing.")
    dates = {
        _parse_canonical_date(item.get("release_date"), "accessed release_date")
        for item in accessed
        if isinstance(item, dict) and item.get("accessed") is True
    }
    if dates != {date(2022, 1, 6), date(2024, 1, 4), PREDICTOR_SNAPSHOT_DATE}:
        raise FutureValidationLockError("The accessed-snapshot ledger changed.")
    if any(
        item.get("independent_final_test_eligible") is not False
        for item in accessed
        if isinstance(item, dict)
    ):
        raise FutureValidationLockError(
            "An opened snapshot was marked eligible for independent validation."
        )

    cohort = value.get("future_candidate_cohort")
    if not isinstance(cohort, dict):
        raise FutureValidationLockError("Future candidate cohort contract is missing.")
    if cohort.get("predictor_snapshot_date") != PREDICTOR_SNAPSHOT_DATE.isoformat():
        raise FutureValidationLockError("The candidate predictor snapshot changed.")
    if cohort.get("future_outcome_labels_used") is not False:
        raise FutureValidationLockError("Candidate membership used future outcomes.")
    if cohort.get("membership_depends_on_future_outcomes") is not False:
        raise FutureValidationLockError(
            "Candidate membership depends on future outcomes."
        )
    if cohort.get("membership_materialized") is not False:
        raise FutureValidationLockError(
            "The static lock must not be rewritten after cohort materialization."
        )
    predictor_archive = cohort.get("predictor_archive")
    if not isinstance(predictor_archive, dict):
        raise FutureValidationLockError("Predictor archive identity is missing.")
    predictor_hash = predictor_archive.get("sha256")
    if not isinstance(predictor_hash, str) or not SHA256_PATTERN.fullmatch(
        predictor_hash
    ):
        raise FutureValidationLockError("Predictor archive SHA-256 is invalid.")
    predictor_path = _safe_project_path(root, predictor_archive.get("path"))
    if predictor_path.exists() and (
        not predictor_path.is_file() or _cached_sha256(predictor_path) != predictor_hash
    ):
        raise FutureValidationLockError("The July 2026 predictor archive changed.")
    prior_sources = cohort.get("prior_exposure_sources")
    if not isinstance(prior_sources, list) or not prior_sources:
        raise FutureValidationLockError("Prior-exposure sources are missing.")
    prior_paths = set()
    for source in prior_sources:
        if not isinstance(source, dict):
            raise FutureValidationLockError("A prior-exposure source is invalid.")
        path_value = source.get("path")
        expected_hash = source.get("sha256")
        if path_value in prior_paths:
            raise FutureValidationLockError("A prior-exposure source is duplicated.")
        prior_paths.add(path_value)
        if not isinstance(expected_hash, str) or not SHA256_PATTERN.fullmatch(
            expected_hash
        ):
            raise FutureValidationLockError(
                "A prior-exposure source SHA-256 is invalid."
            )
        source_path = _safe_project_path(root, path_value)
        if source_path.exists() and (
            not source_path.is_file() or _cached_sha256(source_path) != expected_hash
        ):
            raise FutureValidationLockError(
                f"Prior-exposure source changed: {source_path}"
            )
    identity_fields = cohort.get("frozen_identity_fields")
    required_identity_fields = {
        "variation_id",
        "predictor_allele_ids",
        "predictor_gene_tokens",
        "candidate_component_sha256",
        "predictor_identity_sha256",
    }
    if not isinstance(identity_fields, list) or not required_identity_fields.issubset(
        identity_fields
    ):
        raise FutureValidationLockError(
            "Frozen candidate identity fields are incomplete."
        )

    feature_lock = candidate.get("frozen_feature_list")
    if not isinstance(feature_lock, dict):
        raise FutureValidationLockError("Frozen feature list is missing.")
    features = feature_lock.get("ordered_features")
    if (
        not isinstance(features, list)
        or len(features) != 64
        or len(set(features)) != 64
    ):
        raise FutureValidationLockError(
            "The frozen feature list is not 64 unique fields."
        )
    feature_audit = _load_json(
        _safe_project_path(root, feature_lock.get("path"))
    )
    if features != feature_audit.get("feature_sets", {}).get(
        "all_allowed_non_leaky"
    ):
        raise FutureValidationLockError("The ordered feature list changed.")

    selection = candidate.get("frozen_candidate_selection_rules")
    if not isinstance(selection, dict):
        raise FutureValidationLockError("Frozen candidate-selection rules are missing.")
    config = _load_json(_safe_project_path(root, selection.get("path")))
    if selection.get("selection_order") != config.get("selection_order"):
        raise FutureValidationLockError("The candidate-selection order changed.")
    if selection.get("primary_metric") != config.get("primary_metric"):
        raise FutureValidationLockError("The primary selection metric changed.")

    critical = value.get("critical_file_hashes")
    if not isinstance(critical, dict) or not critical:
        raise FutureValidationLockError("Critical lock file hashes are missing.")
    for name, item in critical.items():
        if not isinstance(item, dict):
            raise FutureValidationLockError(f"Critical hash entry is invalid: {name}")
        expected_hash = item.get("sha256")
        if not isinstance(expected_hash, str) or not SHA256_PATTERN.fullmatch(
            expected_hash
        ):
            raise FutureValidationLockError(f"Critical SHA-256 is invalid: {name}")
        path = _safe_project_path(root, item.get("path"))
        if not path.is_file() or sha256_file(path) != expected_hash:
            raise FutureValidationLockError(f"Critical frozen file changed: {path}")
    return value


def validate_future_answer_snapshot(
    lock: dict[str, Any], metadata: dict[str, Any], root: Path | None = None
) -> date:
    """Reject any answer source that is early, unofficial, or previously opened."""
    policy = lock.get("snapshot_policy")
    if not isinstance(policy, dict):
        raise FutureValidationLockError("Snapshot policy is missing.")
    release_date = _parse_canonical_date(
        metadata.get("release_date"), "future answer release_date"
    )
    minimum = _parse_canonical_date(
        policy.get("earliest_acceptable_future_outcome_snapshot"),
        "earliest_acceptable_future_outcome_snapshot",
    )
    if release_date < minimum or release_date <= PREDICTOR_SNAPSHOT_DATE:
        raise FutureValidationLockError(
            "A final answer snapshot must be January 2027 or later."
        )
    if metadata.get("official_clinvar_snapshot") is not True:
        raise FutureValidationLockError(
            "The final answer must be an official snapshot."
        )
    if metadata.get("previously_accessed_by_project") is not False:
        raise FutureValidationLockError(
            "The proposed final answer was already accessed."
        )
    if metadata.get("labels_loaded_before_prediction_commitment") is not False:
        raise FutureValidationLockError(
            "Future labels were loaded before predictions were committed."
        )
    archive_hash = metadata.get("archive_sha256")
    if not isinstance(archive_hash, str) or not SHA256_PATTERN.fullmatch(archive_hash):
        raise FutureValidationLockError("Future answer archive SHA-256 is invalid.")
    source_url = metadata.get("source_url")
    if not isinstance(source_url, str) or not source_url.startswith(
        "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/"
    ):
        raise FutureValidationLockError("Future answer source is not official NCBI.")
    expected_filename = f"variant_summary_{release_date:%Y-%m}.txt.gz"
    if not source_url.endswith(f"/{expected_filename}"):
        raise FutureValidationLockError(
            "Future answer filename does not match its release date."
        )
    if root is not None:
        archive_path = _safe_project_path(Path(root), metadata.get("path"))
        if archive_path.name != expected_filename:
            raise FutureValidationLockError(
                "Future answer path does not match its release date."
            )
        if not archive_path.is_file() or sha256_file(archive_path) != archive_hash:
            raise FutureValidationLockError(
                "Future answer metadata does not authenticate its archive."
            )
        sidecar_path = _safe_project_path(
            Path(root), metadata.get("official_metadata_path")
        )
        sidecar_hash = metadata.get("official_metadata_sha256")
        if (
            not isinstance(sidecar_hash, str)
            or not SHA256_PATTERN.fullmatch(sidecar_hash)
            or not sidecar_path.is_file()
            or sha256_file(sidecar_path) != sidecar_hash
        ):
            raise FutureValidationLockError(
                "Official future-answer provenance sidecar is invalid."
            )
        sidecar = _load_json(sidecar_path)
        if sidecar.get("release_date") != release_date.isoformat() or sidecar.get(
            "source_url"
        ) != source_url or sidecar.get("checksum") != archive_hash or sidecar.get(
            "size_bytes"
        ) != archive_path.stat().st_size:
            raise FutureValidationLockError(
                "Official future-answer provenance does not match the archive."
            )
    return release_date


def future_validation_status(root: Path) -> dict[str, Any]:
    """Return a sealed status unless every future-data completion gate passes."""
    root = Path(root).resolve()
    lock = validate_future_validation_lock(root)
    completion = future_completion_status(
        root,
        lock,
        lambda current_lock, metadata: validate_future_answer_snapshot(
            current_lock, metadata, root
        ),
    )
    if completion is not None:
        if completion.get("final_test_evaluated") is True:
            return {
                **completion,
                "future_validation_status": "COMPLETE",
                "headline": "One-time future validation complete.",
                "message": (
                    "The precommitted future validation completed without changing "
                    "the frozen V9.1 candidate."
                ),
                "warning": CONTAMINATION_WARNING,
            }
        return {
            **completion,
            "future_validation_status": DASHBOARD_STATUS,
            "headline": "Predictions are Git-sealed; future labels remain unopened.",
            "message": FUTURE_VALIDATION_MESSAGE,
            "warning": CONTAMINATION_WARNING,
            "official_model": False,
            "earliest_acceptable_future_outcome_snapshot": (
                MINIMUM_ANSWER_SNAPSHOT_DATE.isoformat()
            ),
        }

    return {
        "status": LOCK_STATUS,
        "future_validation_status": DASHBOARD_STATUS,
        "headline": FUTURE_VALIDATION_MESSAGE,
        "message": FUTURE_VALIDATION_MESSAGE,
        "warning": CONTAMINATION_WARNING,
        "final_test_evaluated": False,
        "official_model": False,
        "earliest_acceptable_future_outcome_snapshot": (
            MINIMUM_ANSWER_SNAPSHOT_DATE.isoformat()
        ),
        "current_git_commit": lock["current_git_commit"],
        "artifact_sha256": lock["v9_1_candidate"]["artifact_sha256"],
        "next_required_action": (
            "Preserve the lock; build and hash predictor-only candidates and "
            "predictions before accessing a qualifying future snapshot."
        ),
        "checklist": lock["january_2027_checklist"],
    }
