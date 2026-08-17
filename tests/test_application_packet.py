"""Safety checks for the student-facing explanation packet."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKET_ROOT = PROJECT_ROOT / "application_packet" / "variant_time_machine"
V9_1_ARTIFACT_SHA256 = "".join(
    ("0d7a19a6289041daf79e56e7e407aa73", "5d691742f01537ef64efbcb937533c13")
)
FUTURE_LOCK_SHA256 = "".join(
    ("2ee5159a0813d9888e513e691fde7d91", "b24987ce4eab40386891358e977b2a2f")
)
PACKET_FILES = {
    "future_validation_summary.md",
    "github_and_dashboard_links.md",
    "judge_q_and_a.md",
    "limitations_and_no_medical_advice.md",
    "mentor_summary.md",
    "one_page_abstract.md",
    "project_timeline.md",
    "ten_minute_judge_explanation.md",
    "thirty_second_explanation.md",
    "three_minute_explanation.md",
    "v8_vs_v9_1_tradeoff.md",
    "voice_check.md",
    "what_i_need_feedback_on.md",
}
BANNED_HYPE = (
    "ground" + "breaking",
    "revolution" + "ary",
    "transform" + "ative",
    "cutting" + "-edge",
    "leveraging" + " ai",
    "harnessing" + " the power of",
    "robust" + " framework",
    "novel" + " paradigm",
    "impactful" + " solution",
    "comprehensive" + " pipeline",
    "state-of" + "-the-art",
    "unlocks" + " the potential",
    "real-world" + " impact",
    "democratizing" + " medicine",
    "precision medicine" + " revolution",
)


def test_packet_has_exactly_the_requested_documents() -> None:
    assert {path.name for path in PACKET_ROOT.glob("*.md")} == PACKET_FILES


def test_packet_has_no_em_dash_hype_or_false_scientific_claims() -> None:
    combined = "\n".join(
        (PACKET_ROOT / name).read_text(encoding="utf-8")
        for name in sorted(PACKET_FILES)
    )
    folded = combined.casefold()
    assert "\u2014" not in combined
    for phrase in BANNED_HYPE:
        assert phrase not in folded
    assert "v9.1 is the official final model" not in folded
    assert "v9.1 clearly beats v8" not in folded
    assert "v9.1 is an independent final result" not in folded
    assert "predicts patient disease" not in folded


def test_packet_preserves_required_status_and_safety_language() -> None:
    combined = "\n".join(
        (PACKET_ROOT / name).read_text(encoding="utf-8")
        for name in sorted(PACKET_FILES)
    )
    assert "00f65baffbb3a64f44112aafa79396cca31ed614" in combined
    assert V9_1_ARTIFACT_SHA256 in combined
    assert FUTURE_LOCK_SHA256 in combined
    assert "no independent final validation" in combined.casefold()
    assert "not medical advice" in combined.casefold()
    assert "january 2027-or-later" in combined.casefold()


def test_packet_adds_vus_subclassing_context_without_attribution_overreach() -> None:
    target_files = {
        "one_page_abstract.md",
        "mentor_summary.md",
        "three_minute_explanation.md",
        "ten_minute_judge_explanation.md",
        "judge_q_and_a.md",
        "limitations_and_no_medical_advice.md",
        "what_i_need_feedback_on.md",
    }
    combined = "\n".join(
        (PACKET_ROOT / name).read_text(encoding="utf-8")
        for name in sorted(target_files)
    )
    folded = combined.casefold()
    for phrase in (
        "vus is not one uniform",
        "vus-low",
        "vus-mid",
        "vus-high",
        "historical validation project",
        "not universal official guideline tiers",
    ):
        assert phrase in folded
    assert "honestly" not in folded
    assert "\u2014" not in combined
    assert "my mentor" not in folded
    assert "official mentor" not in folded
    assert "endorsed the project" not in folded
    assert "outside expert" not in folded
    assert "source note" not in folded
    assert "variant time machine invented vus subclassing" not in folded
    assert "replaces expert variant interpretation" not in folded

    questions = (PACKET_ROOT / "judge_q_and_a.md").read_text(encoding="utf-8")
    for question in (
        "Don't scientists already know some VUS are more suspicious than others?",
        "How is your project different from VUS subclassing?",
        "Does this mean your model is just learning existing expert evidence?",
        (
            "Why does the project still matter if VUS-low, VUS-mid, and VUS-high "
            "already exist?"
        ),
        (
            "Would your model be useful if professional guidelines add official VUS "
            "subclasses?"
        ),
    ):
        assert question in questions
