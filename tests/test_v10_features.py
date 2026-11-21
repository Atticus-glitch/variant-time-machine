from variant_time_machine.v10_features import (
    V10_NEW_FEATURE_NAMES,
    SnapshotEvidence,
    assign_gene,
    classification_group,
    consequence_detail,
    parse_missense,
)


def test_consequence_detail_splits_noncoding():
    donor, acceptor, deep, _, utr5, utr3, start, stop = consequence_detail(
        "NM_000140.5(FECH):c.67+5G>A"
    )
    assert (donor, acceptor, deep) == (1.0, 0.0, 0.0)
    assert consequence_detail("NM_006593.4(TBR1):c.970-3C>G")[1] == 1.0
    assert consequence_detail("NM_015189.3(EXOC6B):c.2309+1169G>T")[2] == 1.0
    assert consequence_detail("NM_016132.5(MYEF2):c.*7920T>C")[5] == 1.0
    assert consequence_detail("NM_1(X):c.-45G>A")[4] == 1.0
    assert consequence_detail("NM_1(X):c.1A>G (p.Met1?)")[6] == 1.0
    assert consequence_detail("NM_1(X):c.3001T>C (p.Ter1001GlnextTer12)")[7] == 1.0
    # canonical +1/+2 stays with V8's canonical splice feature
    assert consequence_detail("NM_1(X):c.67+1G>A")[:3] == (0.0, 0.0, 0.0)


def test_parsers():
    assert parse_missense("NM_000410.4(HFE):c.187C>G (p.His63Asp)") == ("His", 63, "Asp")
    assert parse_missense("NM_1(X):c.10C>T (p.Arg4Ter)") is None
    assert parse_missense("NM_1(X):c.12C>T (p.Arg4=)") is None
    assert parse_missense("NM_1(X):c.34del (p.Arg12Glyfs*5)") is None
    assert parse_missense("NM_1(X):c.34_36del (p.Arg12_Gly13delinsSer)") is None
    assert assign_gene("NM_000218.3(KCNQ1):c.1A>G", "KCNQ1OT1") == "KCNQ1OT1"
    assert assign_gene("NM_000218.3(KCNQ1):c.1A>G", "KCNQ1, KCNQ1OT1") == "KCNQ1"
    assert assign_gene("NM_000410.4(HFE):c.187C>G", "") == "HFE"
    assert assign_gene("NC_000017.10:g.123dup", "PRPF8") == "PRPF8"
    assert assign_gene("NC_000017.10:g.123dup", "A, B") is None
    assert classification_group("Pathogenic/Likely pathogenic") == "plp"
    assert classification_group("Likely benign,Benign") == "blb"
    assert classification_group("Uncertain significance") == "vus"
    assert classification_group("Conflicting interpretations of pathogenicity") == "other"


def _row(vid, name, significance, origin="germline"):
    return {
        "variation_id": vid,
        "names": name,
        "gene_symbols": "",
        "clinical_significances": significance,
        "origin_simple_values": origin,
    }


def test_evidence_counts_exclude_the_target_itself():
    rows = [
        _row("1", "NM_1(G):c.1A>T (p.Arg10Trp)", "Uncertain significance"),
        _row("2", "NM_1(G):c.2A>T (p.Arg10Gln)", "Pathogenic"),
        _row("3", "NM_1(G):c.3A>T (p.Leu13Pro)", "Likely pathogenic"),
        _row("4", "NM_1(G):c.4A>T (p.Ala40Val)", "Benign"),
        _row("5", "NM_1(G):c.5A>T (p.Arg10Trp)", "Pathogenic", origin="somatic"),
    ]
    evidence = SnapshotEvidence(rows)
    values = evidence.features("1", rows[0]["names"], "")
    residue = dict(zip(V10_NEW_FEATURE_NAMES[8:16], values[:8], strict=True))
    gene = dict(zip(V10_NEW_FEATURE_NAMES[16:25], values[8:], strict=True))
    assert residue["residue_parsed"] == 1.0
    assert residue["log1p_same_residue_plp"] > 0  # record 2, same residue
    assert residue["same_aa_change_plp"] == 0.0  # record 5 is somatic, ignored
    assert residue["log1p_window5_plp"] > 0  # record 3, 3 residues away
    assert residue["log1p_window25_blb"] == 0.0  # record 4 is 30 residues away
    assert gene["log1p_gene_vus"] == 0.0  # the target's own VUS is removed
    assert abs(gene["gene_missense_path_fraction"] - (2 + 1) / (2 + 1 + 2)) < 1e-9
