"""V10 features: consequence detail, residue evidence, gene evidence, gene constraint.

Every feature is computed from one predictor snapshot (a ClinVar release that was
public on the prediction date) or from the gnomAD v2.1.1 constraint table (2019).
Definitions follow research/ai-temporal-v10-preregistration.md exactly.
"""

from __future__ import annotations

import bisect
import gzip
import math
import re
import sqlite3
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONSEQUENCE_DETAIL_FEATURES = (
    "splice_region_donor",
    "splice_region_acceptor",
    "deep_intronic",
    "log1p_intronic_offset",
    "utr5",
    "utr3",
    "start_loss",
    "stop_loss",
)
RESIDUE_FEATURES = (
    "residue_parsed",
    "log1p_same_residue_plp",
    "log1p_same_residue_blb",
    "same_aa_change_plp",
    "log1p_window5_plp",
    "log1p_window5_blb",
    "log1p_window25_plp",
    "log1p_window25_blb",
)
GENE_FEATURES = (
    "gene_context_missing",
    "log1p_gene_missense_plp",
    "log1p_gene_missense_blb",
    "gene_missense_path_fraction",
    "log1p_gene_lof_plp",
    "log1p_gene_all_plp",
    "log1p_gene_all_blb",
    "gene_all_path_fraction",
    "log1p_gene_vus",
)
CONSTRAINT_FEATURES = ("constraint_missing", "mis_z", "oe_mis", "oe_lof_upper", "pli")
V10_NEW_FEATURE_NAMES = (
    CONSEQUENCE_DETAIL_FEATURES + RESIDUE_FEATURES + GENE_FEATURES + CONSTRAINT_FEATURES
)

AMINO_ACIDS_3 = {
    "Ala", "Arg", "Asn", "Asp", "Cys", "Gln", "Glu", "Gly", "His", "Ile",
    "Leu", "Lys", "Met", "Phe", "Pro", "Ser", "Thr", "Trp", "Tyr", "Val",
}  # fmt: skip
PATHOGENIC = {
    "pathogenic",
    "likely pathogenic",
    "pathogenic/likely pathogenic",
    "likely pathogenic/pathogenic",
}
BENIGN = {"benign", "likely benign", "benign/likely benign", "likely benign/benign"}

_GENE_IN_NAME = re.compile(r"\(([A-Za-z0-9][A-Za-z0-9\-\.@_]*)\):c\.")
# The lookahead stops frameshifts (p.Arg12Glyfs*5), extensions and indels from
# parsing as missense (fix from the 2026-11-21 leakage audit).
_MISSENSE = re.compile(
    r"p\.\(?([A-Z][a-z]{2})(\d+)([A-Z][a-z]{2})(?![a-z]|fs|ext|del|ins|dup|_|\*)\)?"
)
_LOF = re.compile(r"p\.\(?[A-Z][a-z]{2}\d+(?:Ter|\*)|p\.\(?[A-Z][a-z]{2}\d+[A-Z][a-z]{2}fs|fs\*|fsTer")
_INTRONIC = re.compile(r"c\.([-*]?\d+)([+-])(\d+)")
_UTR5 = re.compile(r"c\.-\d+(?![+-]\d)")
_UTR3 = re.compile(r"c\.\*\d+(?![+-]\d)")
_START_LOSS = re.compile(r"p\.\(?(?:Met1(?:\?|[A-Z][a-z]{2}|del)|0(?![\d.]))")
_STOP_LOSS = re.compile(r"p\.\(?(?:Ter|\*)\d+\S*ext")


def _normalize_gene(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().upper()


def gene_tokens(value: object) -> set[str]:
    """Same normalization as V8: NFKC, uppercase, split on comma/semicolon/pipe."""
    text = unicodedata.normalize("NFKC", str(value or "")).upper()
    return {
        token.strip()
        for token in re.split(r"[,;|]", text)
        if token.strip() and token.strip() not in {"-", "NOT PROVIDED"}
    }


def assign_gene(names: object, gene_symbols: object) -> str | None:
    """Gene from the HGVS name, but only if the record's own gene tokens agree.

    The gene tokens are what the gene-disjoint splits use, so a name gene outside
    them (e.g. name KCNQ1, tokens KCNQ1OT1) must not pull in another gene's
    evidence (fix from the 2026-11-21 leakage audit).
    """
    tokens = gene_tokens(gene_symbols)
    match = _GENE_IN_NAME.search(str(names or ""))
    if match:
        gene = _normalize_gene(match.group(1))
        if not tokens or gene in tokens:
            return gene
    return next(iter(tokens)) if len(tokens) == 1 else None


def classification_group(value: object) -> str:
    """'plp', 'blb', 'vus' or 'other', using exact compatible categories only."""
    items = {
        re.sub(r"\s+", " ", item).strip().casefold()
        for item in str(value or "").replace(";", ",").split(",")
        if item.strip() and item.strip() != "-"
    }
    if not items:
        return "other"
    if items <= PATHOGENIC:
        return "plp"
    if items <= BENIGN:
        return "blb"
    if items == {"uncertain significance"}:
        return "vus"
    return "other"


def is_germline(origin_simple_values: object) -> bool:
    return "germline" in str(origin_simple_values or "").casefold()


def parse_missense(names: object) -> tuple[str, int, str] | None:
    """(ref, position, alt) for a single amino acid substitution, else None."""
    match = _MISSENSE.search(str(names or ""))
    if not match:
        return None
    ref, position, alt = match.group(1), int(match.group(2)), match.group(3)
    if ref not in AMINO_ACIDS_3 or alt not in AMINO_ACIDS_3 or ref == alt:
        return None
    return ref, position, alt


def consequence_detail(names: object) -> tuple[float, ...]:
    text = str(names or "")
    donor = acceptor = deep = 0.0
    offset_value = 0.0
    intronic = _INTRONIC.search(text)
    if intronic:
        sign, offset = intronic.group(2), int(intronic.group(3))
        offset_value = math.log1p(offset)
        if sign == "+" and 3 <= offset <= 6:
            donor = 1.0
        elif sign == "-" and 3 <= offset <= 12:
            acceptor = 1.0
        elif offset > 2:
            deep = 1.0
    utr5 = float(not intronic and bool(_UTR5.search(text)))
    utr3 = float(not intronic and bool(_UTR3.search(text)))
    return (
        donor,
        acceptor,
        deep,
        offset_value,
        utr5,
        utr3,
        float(bool(_START_LOSS.search(text))),
        float(bool(_STOP_LOSS.search(text))),
    )


@dataclass
class _GeneEvidence:
    missense_plp: int = 0
    missense_blb: int = 0
    lof_plp: int = 0
    all_plp: int = 0
    all_blb: int = 0
    vus: int = 0
    # sorted residue lists of (position, variation_id, group, ref, alt)
    residues: list[tuple[int, str, str, str, str]] = field(default_factory=list)


@dataclass
class _RecordContribution:
    gene: str | None
    group: str
    missense: tuple[str, int, str] | None
    lof: bool


class SnapshotEvidence:
    """Gene- and residue-level evidence from one predictor snapshot."""

    def __init__(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self.genes: dict[str, _GeneEvidence] = defaultdict(_GeneEvidence)
        self.records: dict[str, _RecordContribution] = {}
        for row in rows:
            if not is_germline(row.get("origin_simple_values")):
                continue
            variation_id = str(row["variation_id"])
            names = row.get("names")
            gene = assign_gene(names, row.get("gene_symbols"))
            group = classification_group(row.get("clinical_significances"))
            missense = parse_missense(names)
            lof = bool(_LOF.search(str(names or "")))
            self.records[variation_id] = _RecordContribution(gene, group, missense, lof)
            if gene is None:
                continue
            evidence = self.genes[gene]
            if group == "plp":
                evidence.all_plp += 1
                if missense:
                    evidence.missense_plp += 1
                if lof:
                    evidence.lof_plp += 1
            elif group == "blb":
                evidence.all_blb += 1
                if missense:
                    evidence.missense_blb += 1
            elif group == "vus":
                evidence.vus += 1
            if missense and group in {"plp", "blb"}:
                evidence.residues.append(
                    (missense[1], variation_id, group, missense[0], missense[2])
                )
        for evidence in self.genes.values():
            evidence.residues.sort()

    def features(self, variation_id: str, names: object, gene_symbols: object) -> tuple[float, ...]:
        variation_id = str(variation_id)
        gene = assign_gene(names, gene_symbols)
        missense = parse_missense(names)
        own = self.records.get(variation_id)
        evidence = self.genes.get(gene) if gene else None

        # Gene features, with the target's own contribution removed.
        if evidence is None:
            gene_values = (float(gene is None),) + (0.0,) * 2 + (0.5,) + (0.0,) * 3 + (0.5,) + (0.0,)
        else:
            counts = {
                "missense_plp": evidence.missense_plp,
                "missense_blb": evidence.missense_blb,
                "lof_plp": evidence.lof_plp,
                "all_plp": evidence.all_plp,
                "all_blb": evidence.all_blb,
                "vus": evidence.vus,
            }
            if own is not None and own.gene == gene:
                if own.group == "plp":
                    counts["all_plp"] -= 1
                    counts["missense_plp"] -= bool(own.missense)
                    counts["lof_plp"] -= own.lof
                elif own.group == "blb":
                    counts["all_blb"] -= 1
                    counts["missense_blb"] -= bool(own.missense)
                elif own.group == "vus":
                    counts["vus"] -= 1
            gene_values = (
                0.0,
                math.log1p(counts["missense_plp"]),
                math.log1p(counts["missense_blb"]),
                (counts["missense_plp"] + 1) / (counts["missense_plp"] + counts["missense_blb"] + 2),
                math.log1p(counts["lof_plp"]),
                math.log1p(counts["all_plp"]),
                math.log1p(counts["all_blb"]),
                (counts["all_plp"] + 1) / (counts["all_plp"] + counts["all_blb"] + 2),
                math.log1p(counts["vus"]),
            )

        # Residue features (missense targets only).
        if missense is None or evidence is None:
            residue_values = (float(missense is not None and gene is not None),) + (0.0,) * 7
            if residue_values[0]:
                residue_values = (1.0,) + (0.0,) * 7
        else:
            ref, position, alt = missense
            same_plp = same_blb = w5_plp = w5_blb = w25_plp = w25_blb = 0
            same_change_plp = False
            items = evidence.residues
            low = bisect.bisect_left(items, (position - 25,))
            high = bisect.bisect_right(items, (position + 25, "￿"))
            for other_position, other_id, group, other_ref, other_alt in items[low:high]:
                if other_id == variation_id:
                    continue
                distance = abs(other_position - position)
                if distance == 0:
                    if other_ref == ref and other_alt == alt:
                        same_change_plp = same_change_plp or group == "plp"
                    elif group == "plp":
                        same_plp += 1
                    else:
                        same_blb += 1
                    continue
                if distance <= 5:
                    if group == "plp":
                        w5_plp += 1
                    else:
                        w5_blb += 1
                if group == "plp":
                    w25_plp += 1
                else:
                    w25_blb += 1
            residue_values = (
                1.0,
                math.log1p(same_plp),
                math.log1p(same_blb),
                float(same_change_plp),
                math.log1p(w5_plp),
                math.log1p(w5_blb),
                math.log1p(w25_plp),
                math.log1p(w25_blb),
            )
        return residue_values + gene_values


def load_snapshot_rows(database: Path, release_role: str) -> Iterable[dict[str, Any]]:
    with sqlite3.connect(f"file:{Path(database).resolve()}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        query = (
            "SELECT variation_id, names, gene_symbols, clinical_significances, "
            "origin_simple_values FROM variant_release WHERE release_role=?"
        )
        for row in connection.execute(query, (release_role,)):
            yield dict(row)


class GeneConstraint:
    """gnomAD v2.1.1 constraint by gene symbol (first row wins on duplicates)."""

    def __init__(self, path: Path) -> None:
        self.table: dict[str, tuple[float, float, float, float]] = {}
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            header = handle.readline().rstrip("\n").split("\t")
            index = {name: header.index(name) for name in ("gene", "mis_z", "oe_mis", "oe_lof_upper", "pLI")}
            for line in handle:
                parts = line.rstrip("\n").split("\t")
                gene = _normalize_gene(parts[index["gene"]])
                if gene in self.table:
                    continue

                def number(name: str, default: float) -> float:
                    raw = parts[index[name]]
                    try:
                        value = float(raw)
                    except ValueError:
                        return default
                    return value if math.isfinite(value) else default

                self.table[gene] = (
                    number("mis_z", 0.0),
                    number("oe_mis", 1.0),
                    number("oe_lof_upper", 1.0),
                    number("pLI", 0.0),
                )

    def features(self, names: object, gene_symbols: object) -> tuple[float, ...]:
        gene = assign_gene(names, gene_symbols)
        values = self.table.get(gene) if gene else None
        if values is None:
            return (1.0, 0.0, 1.0, 1.0, 0.0)
        return (0.0, *values)


def v10_new_features(
    row: Mapping[str, Any], evidence: SnapshotEvidence, constraint: GeneConstraint
) -> tuple[float, ...]:
    names = row.get("names")
    gene_symbols = row.get("gene_symbols")
    values = (
        consequence_detail(names)
        + evidence.features(str(row["variation_id"]), names, gene_symbols)
        + constraint.features(names, gene_symbols)
    )
    if len(values) != len(V10_NEW_FEATURE_NAMES):
        raise RuntimeError("V10 feature length changed.")
    return values
