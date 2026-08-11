"""Deterministic predictor-only cohort construction for future V9.1 validation."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sqlite3
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

from variant_time_machine.ai_temporal_v8 import (
    V8_FEATURE_NAMES,
    _gene_tokens,
    v8_features,
)
from variant_time_machine.config import ClinVarRelease
from variant_time_machine.historical_variants import (
    _build_release_summaries,
    _create_schema,
    _ingest_release,
)
from variant_time_machine.v8_presentation import sha256_file

PREDICTOR_DATE = "2026-07-02"
MEMBERSHIP_COLUMNS = (
    "variation_id",
    "predictor_snapshot_date",
    "predictor_allele_ids",
    "predictor_gene_tokens",
    "candidate_component_sha256",
    "predictor_identity_sha256",
)
EXCLUSION_COLUMNS = (
    "variation_id",
    "predictor_snapshot_date",
    "predictor_allele_ids",
    "predictor_gene_tokens",
    "candidate_component_sha256",
    "exclusion_reasons",
)
FEATURE_COLUMNS = ("variation_id", *V8_FEATURE_NAMES)


class FutureCandidateCohortError(RuntimeError):
    """Raised when predictor-only membership cannot be built reproducibly."""


def _json_array(values: Iterable[str]) -> str:
    return json.dumps(sorted(set(values)), ensure_ascii=True, separators=(",", ":"))


def _sha256_json(value: object) -> str:
    encoded = json.dumps(
        value, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    ).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def _canonical_variation_id(value: object) -> str | None:
    text = str(value or "").strip()
    if not text or not text.isascii() or not text.isdecimal():
        return None
    canonical = str(int(text))
    return canonical if canonical == text else None


def _split_aggregate(value: object) -> set[str]:
    return {
        item.strip()
        for item in str(value or "").split(",")
        if item.strip()
    }


def _canonical_allele_ids(value: object) -> set[str]:
    values = _split_aggregate(value)
    return {
        canonical
        for item in values
        if (canonical := _canonical_variation_id(item)) is not None
    }


def _prior_exposure(
    root: Path, sources: list[dict[str, Any]]
) -> tuple[set[str], set[str]]:
    identifiers: set[str] = set()
    genes: set[str] = set()
    for source in sources:
        path = root / source["path"]
        if not path.is_file() or sha256_file(path) != source["sha256"]:
            raise FutureCandidateCohortError(f"Prior-exposure source changed: {path}")
        if path.suffix == ".sqlite3":
            with sqlite3.connect(
                f"file:{path.resolve()}?mode=ro", uri=True
            ) as database:
                columns = {
                    row[1] for row in database.execute("PRAGMA table_info(predictions)")
                }
                required = {"variation_id", "old_gene_symbols", "new_gene_symbols"}
                if not required.issubset(columns):
                    raise FutureCandidateCohortError(
                        f"Prior-exposure database schema changed: {path}"
                    )
                for identifier, old_genes, new_genes in database.execute(
                    "SELECT variation_id,old_gene_symbols,new_gene_symbols "
                    "FROM predictions"
                ):
                    canonical = _canonical_variation_id(identifier)
                    if canonical:
                        identifiers.add(canonical)
                    genes.update(_gene_tokens(old_genes))
                    genes.update(_gene_tokens(new_genes))
        elif path.suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    identifier = row.get("variation_id", row.get("Variation ID"))
                    canonical = _canonical_variation_id(identifier)
                    if canonical:
                        identifiers.add(canonical)
                    genes.update(
                        _gene_tokens(row.get("gene_symbols", row.get("gene")))
                    )
        elif path.suffix == ".json":
            payload = json.loads(path.read_text(encoding="utf-8"))

            def walk(value: object) -> None:
                if isinstance(value, dict):
                    for key, item in value.items():
                        if key in {"variation_id", "variant_id", "Variation ID"}:
                            canonical = _canonical_variation_id(item)
                            if canonical:
                                identifiers.add(canonical)
                        if key in {"accession", "vcv_accession"} and isinstance(
                            item, str
                        ):
                            match = item.upper().removeprefix("VCV").split(".")[0]
                            canonical = _canonical_variation_id(
                                match.lstrip("0") or "0"
                            )
                            if canonical:
                                identifiers.add(canonical)
                        if key in {"gene", "gene_symbols", "GeneSymbol"}:
                            genes.update(_gene_tokens(item))
                        walk(item)
                elif isinstance(value, list):
                    for item in value:
                        walk(item)

            walk(payload)
        else:
            raise FutureCandidateCohortError(
                f"Unsupported prior-exposure source: {path}"
            )
    return identifiers, genes


def _component_hashes(rows: list[dict[str, Any]]) -> dict[str, str]:
    parent: dict[str, str] = {}

    def find(token: str) -> str:
        parent.setdefault(token, token)
        while parent[token] != token:
            parent[token] = parent[parent[token]]
            token = parent[token]
        return token

    def union(left: str, right: str) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[max(left_root, right_root)] = min(left_root, right_root)

    for row in rows:
        tokens = row["gene_tokens"]
        first = tokens[0]
        for token in tokens[1:]:
            union(first, token)
    component_tokens: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        root = find(row["gene_tokens"][0])
        component_tokens[root].update(row["gene_tokens"])
    component_hashes = {
        root: _sha256_json(sorted(tokens))
        for root, tokens in component_tokens.items()
    }
    return {
        row["variation_id"]: component_hashes[find(row["gene_tokens"][0])]
        for row in rows
    }


def _candidate_rows(database: sqlite3.Connection) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    database.row_factory = sqlite3.Row
    query = """
        SELECT *
        FROM variant_release
        WHERE release_role='predictor'
        ORDER BY CAST(variation_id AS INTEGER),variation_id
    """
    for raw in database.execute(query):
        predictor_row = dict(raw)
        identifier = predictor_row["variation_id"]
        allele_ids = predictor_row["allele_ids"]
        gene_symbols = predictor_row["gene_symbols"]
        clinical_significances = predictor_row["clinical_significances"]
        origin_simple_values = predictor_row["origin_simple_values"]
        source_row_count = predictor_row["source_row_count"]
        canonical = _canonical_variation_id(identifier)
        raw_alleles = _split_aggregate(allele_ids)
        alleles = _canonical_allele_ids(allele_ids)
        genes = sorted(_gene_tokens(gene_symbols))
        classifications = _split_aggregate(clinical_significances)
        origins = {value.casefold() for value in _split_aggregate(origin_simple_values)}
        reasons = []
        if canonical is None:
            reasons.append("noncanonical_variation_id")
        if classifications != {"Uncertain significance"}:
            reasons.append("not_exact_aggregate_vus")
        if origins != {"germline"}:
            reasons.append("not_exclusively_germline")
        if not alleles or len(alleles) != len(raw_alleles):
            reasons.append("missing_allele_identity")
        if not genes:
            reasons.append("missing_gene_tokens")
        rows.append(
            {
                "variation_id": canonical or str(identifier or "").strip(),
                "allele_ids": sorted(alleles),
                "gene_tokens": genes,
                "source_row_count": int(source_row_count),
                "base_exclusion_reasons": reasons,
                "predictor_row": predictor_row,
            }
        )
    return rows


def _write_csv(
    path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=columns,
            extrasaction="raise",
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writeheader()
        writer.writerows(rows)


def build_future_candidate_identity(
    root: Path, output_dir: Path
) -> dict[str, Any]:
    """Materialize exact July identities without loading a future answer snapshot."""
    root = Path(root).resolve()
    output_dir = Path(output_dir).resolve()
    lock = json.loads(
        (root / "outputs/final_validation/future_validation_lock.json").read_text(
            encoding="utf-8"
        )
    )
    cohort = lock["future_candidate_cohort"]
    archive = root / cohort["predictor_archive"]["path"]
    if sha256_file(archive) != cohort["predictor_archive"]["sha256"]:
        raise FutureCandidateCohortError("The July 2026 predictor archive changed.")
    prior_ids, prior_genes = _prior_exposure(
        root, cohort["prior_exposure_sources"]
    )

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".future-cohort.", dir=output_dir.parent))
    try:
        index_path = temporary / "predictor.sqlite3"
        with sqlite3.connect(index_path) as database:
            _create_schema(database)
            release = ClinVarRelease(
                label="predictor",
                release_date=date.fromisoformat(PREDICTOR_DATE),
                source_url=cohort["predictor_archive"]["source_url"],
                expected_size_bytes=cohort["predictor_archive"]["size_bytes"],
                expected_sha256=cohort["predictor_archive"]["sha256"],
            )
            source_rows = _ingest_release(
                database,
                release,
                "predictor",
                archive,
                batch_size=20_000,
                progress=None,
            )
            _build_release_summaries(database)
            candidates = _candidate_rows(database)

        graph_rows = [row for row in candidates if not row["base_exclusion_reasons"]]
        component_hashes = _component_hashes(graph_rows)
        blocked_components = {
            component_hashes[row["variation_id"]]
            for row in graph_rows
            if row["variation_id"] in prior_ids
            or bool(set(row["gene_tokens"]) & prior_genes)
        }
        membership = []
        exclusions = []
        feature_rows = []
        for row in candidates:
            reasons = list(row["base_exclusion_reasons"])
            component_hash = component_hashes.get(row["variation_id"], "")
            if not reasons and row["variation_id"] in prior_ids:
                reasons.append("prior_variation_id")
            if not reasons and component_hash in blocked_components:
                reasons.append("component_touches_prior_exposure")
            identity = {
                "variation_id": row["variation_id"],
                "predictor_snapshot_date": PREDICTOR_DATE,
                "predictor_allele_ids": row["allele_ids"],
                "predictor_gene_tokens": row["gene_tokens"],
                "candidate_component_sha256": component_hash,
            }
            serialized = {
                "variation_id": row["variation_id"],
                "predictor_snapshot_date": PREDICTOR_DATE,
                "predictor_allele_ids": _json_array(row["allele_ids"]),
                "predictor_gene_tokens": _json_array(row["gene_tokens"]),
                "candidate_component_sha256": component_hash,
            }
            if reasons:
                exclusions.append(
                    {
                        **serialized,
                        "exclusion_reasons": _json_array(reasons),
                    }
                )
            else:
                membership.append(
                    {
                        **serialized,
                        "predictor_identity_sha256": _sha256_json(identity),
                    }
                )
                values = v8_features(row["predictor_row"], PREDICTOR_DATE)
                feature_rows.append(
                    {
                        "variation_id": row["variation_id"],
                        **dict(zip(V8_FEATURE_NAMES, values, strict=True)),
                    }
                )
        membership.sort(key=lambda row: int(row["variation_id"]))
        feature_rows.sort(key=lambda row: int(row["variation_id"]))
        exclusions.sort(
            key=lambda row: (
                0 if row["variation_id"].isdecimal() else 1,
                int(row["variation_id"]) if row["variation_id"].isdecimal() else 0,
                row["variation_id"],
            )
        )
        _write_csv(
            temporary / "future_candidate_membership.csv",
            MEMBERSHIP_COLUMNS,
            membership,
        )
        _write_csv(
            temporary / "future_prior_exclusion_ledger.csv",
            EXCLUSION_COLUMNS,
            exclusions,
        )
        _write_csv(
            temporary / "future_unlabeled_features.csv",
            FEATURE_COLUMNS,
            feature_rows,
        )
        manifest = {
            "schema_version": 1,
            "status": "PREDICTOR_ONLY_COHORT_MATERIALIZED",
            "future_outcome_labels_used": False,
            "predictor_snapshot_date": PREDICTOR_DATE,
            "predictor_archive_sha256": cohort["predictor_archive"]["sha256"],
            "builder_sha256": sha256_file(Path(__file__)),
            "future_validation_payload_sha256": lock["integrity"][
                "payload_sha256"
            ],
            "prior_exposure_source_hashes": {
                item["path"]: item["sha256"]
                for item in cohort["prior_exposure_sources"]
            },
            "source_rows": source_rows,
            "included_candidates": len(membership),
            "excluded_candidates": len(exclusions),
            "included_components": len(
                {row["candidate_component_sha256"] for row in membership}
            ),
            "membership_sha256": sha256_file(
                temporary / "future_candidate_membership.csv"
            ),
            "prior_exclusion_ledger_sha256": sha256_file(
                temporary / "future_prior_exclusion_ledger.csv"
            ),
            "unlabeled_features_sha256": sha256_file(
                temporary / "future_unlabeled_features.csv"
            ),
            "membership_columns": list(MEMBERSHIP_COLUMNS),
            "exclusion_columns": list(EXCLUSION_COLUMNS),
            "feature_columns": list(FEATURE_COLUMNS),
        }
        (temporary / "future_candidate_identity_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        filenames = (
            "future_candidate_membership.csv",
            "future_prior_exclusion_ledger.csv",
            "future_unlabeled_features.csv",
            "future_candidate_identity_manifest.json",
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        existing = [
            filename for filename in filenames if (output_dir / filename).exists()
        ]
        if existing:
            raise FileExistsError(
                "Future candidate output already exists: " + ", ".join(existing)
            )
        for filename in filenames:
            (temporary / filename).replace(output_dir / filename)
        shutil.rmtree(temporary, ignore_errors=True)
        return manifest
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
