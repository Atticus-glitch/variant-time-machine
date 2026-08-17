"""Dashboard safeguards for published V9.1 internal-development evidence."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from variant_time_machine.future_validation_lock import FutureValidationLockError
from variant_time_machine.pilot_workspace import empty_workspace, save_workspace
from website.dashboard.app import create_app


@pytest.fixture
def client(tmp_path: Path) -> FlaskClient:
    workspace = tmp_path / "pilot_workspace.json"
    save_workspace(workspace, empty_workspace())
    app = create_app({"TESTING": True, "PILOT_WORKSPACE_PATH": workspace})
    return app.test_client()


def test_v9_1_summary_exposes_nested_metrics_and_locks(client: FlaskClient) -> None:
    response = client.get("/api/v9-1/summary")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["manifest"]["official_v9_1_model"] is False
    assert payload["manifest"]["final_test_evaluated"] is False
    assert payload["selected"]["candidate"] == "nested_family_selection_procedure"
    assert payload["confusion_matrix"] == {"TN": 708, "FP": 106, "FN": 19, "TP": 167}
    mlp = next(row for row in payload["candidates"] if row["candidate"] == "small_mlp")
    assert mlp["status"] == "invalid_protocol_mismatch_not_ranked"


def test_v9_1_case_explorer_filters_and_paginates(client: FlaskClient) -> None:
    errors = client.get("/api/v9-1/cases?correctness=wrong&page_size=10")
    assert errors.status_code == 200
    payload = errors.get_json()
    assert payload["total"] == 125
    assert len(payload["items"]) == 10
    assert all(row["v9_1_correct"] == "False" for row in payload["items"])

    disagreement = client.get("/api/v9-1/cases?disagreement=v9&page_size=100")
    assert disagreement.get_json()["total"] == 69
    assert client.get("/api/v9-1/cases?page=bad").status_code == 400


def test_v9_1_pages_and_safe_downloads_load(client: FlaskClient) -> None:
    training = client.get("/v9_training.html").get_data(as_text=True)
    results = client.get("/v9_results.html").get_data(as_text=True)
    explorer = client.get("/v9_explorer.html").get_data(as_text=True)
    assert "V9.1 Model Search" in training
    assert "Why Original V9 Scored Lower" in training
    tradeoff = client.get("/v9_tradeoff.html").get_data(as_text=True)
    assert "V9.1 Development Result" in results
    assert "What V9.1 improved" in results
    assert "V8 false negatives" in results and ">31<" in results
    assert "V9.1 false negatives" in results and ">19<" in results
    assert "V8 vs V9.1 Tradeoff" in tradeoff
    assert "V9.1 is not simply better or worse" in tradeoff
    assert "cannot honestly claim V9.1 clearly beat V8 overall" in tradeoff
    assert 'id="v9-1-case-rows"' in explorer
    assert client.get("/api/v9-1/download/run_manifest.json").status_code == 200
    assert client.get("/api/v9-1/download/model.joblib").status_code == 404
    assert client.get("/api/v9-1/figure/v9_1_false_negatives.png").status_code == 200


def test_final_validation_is_pending_and_homepage_is_honest(
    client: FlaskClient,
) -> None:
    response = client.get("/api/final-validation/status")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "SEALED_WAITING_FOR_FUTURE_DATA"
    assert payload["future_validation_status"] == "SEALED"
    assert payload["final_test_evaluated"] is False
    assert payload["official_model"] is False
    assert payload["headline"] == (
        "V9.1 is frozen as an internal-development candidate. No independent final "
        "validation has been completed. The project is waiting for a genuinely "
        "unopened January 2027-or-later ClinVar snapshot. Do not use the opened "
        "1,000-record development cohort as final validation. Predictions must be "
        "saved and hashed before future labels are opened."
    )
    assert payload["earliest_acceptable_future_outcome_snapshot"] == "2027-01-01"
    assert payload["warning"] == (
        "Changing the model after inspecting future labels invalidates the sealed test."
    )

    homepage = client.get("/").get_data(as_text=True)
    assert "Frozen retrospective result" in homepage and "89.5%" in homepage
    assert "Internal-development candidate" in homepage and "87.5%" in homepage
    assert "False negatives" in homepage and ">31<" in homepage
    assert "False negatives" in homepage and ">19<" in homepage
    assert "Final validation" in homepage
    assert "not a final model" in homepage
    assert "Future Validation Lock" in homepage
    assert 'id="future-validation-lock-status">SEALED<' in homepage
    assert (
        "waiting for a genuinely unopened January 2027-or-later ClinVar snapshot"
        in homepage
    )
    assert "cannot be reused as independent final validation" in homepage
    assert "Hash and commit the predictions" in homepage
    assert "Changing the model after inspecting future labels invalidates" in homepage


def test_dashboard_copy_has_no_rendering_placeholders_or_false_claims(
    client: FlaskClient,
) -> None:
    routes = (
        "/",
        "/overview.html",
        "/v9_results.html",
        "/v9_tradeoff.html",
        "/v9_training.html",
        "/v9_explorer.html",
    )
    combined = "\n".join(client.get(route).get_data(as_text=True) for route in routes)
    for broken in ("[object Object]", ">undefined<", ">NaN<"):
        assert broken not in combined
    assert "V9.1 is the official final model" not in combined
    assert "V9.1 is an independent final result" not in combined
    assert "<h2>V9.1 Clearly Beat V8" not in combined
    assert "cannot honestly claim V9.1 clearly beat V8 overall" in combined
    assert "clinically validated" not in combined.casefold()
    assert "supports clinical use" not in combined.casefold()
    assert "for medical use" not in combined.casefold()


def test_explanation_packet_links_and_documents_load(client: FlaskClient) -> None:
    documents = {
        "one_page_abstract.html": "Variant Time Machine: One-Page Abstract",
        "thirty_second_explanation.html": "Thirty-Second Explanation",
        "three_minute_explanation.html": "Three-Minute Explanation",
        "ten_minute_judge_explanation.html": "Ten-Minute Judge Explanation",
        "judge_q_and_a.html": "Judge Questions and Answers",
        "v8_vs_v9_1_tradeoff.html": "V8 vs. V9.1: The Tradeoff",
        "future_validation_summary.html": "Future Validation Summary",
        "project_timeline.html": "Project Timeline",
        "limitations_and_no_medical_advice.html": "Limitations and No Medical Advice",
        "what_i_need_feedback_on.html": "What I Need Feedback On",
        "mentor_summary.html": (
            "Variant Time Machine: Feedback Summary for Potential Reviewers"
        ),
    }
    homepage = client.get("/").get_data(as_text=True)
    assert "Documents for teachers, reviewers, judges, and applications" in homepage
    for filename, title in documents.items():
        route = f"/application_packet/{filename}"
        assert f'href="{route}"' in homepage
        response = client.get(route)
        assert response.status_code == 200
        page = response.get_data(as_text=True)
        assert title in page
        assert 'class="packet-document"' in page
        assert 'href="/static/packet.css"' in page
        assert "Back to packet" in page
    raw = client.get("/application_packet/one_page_abstract.md")
    assert raw.status_code == 200
    assert raw.mimetype == "text/markdown"
    for filename in ("github_and_dashboard_links.html", "voice_check.html"):
        response = client.get(f"/application_packet/{filename}")
        assert response.status_code == 200
        assert 'class="packet-document"' in response.get_data(as_text=True)
    assert client.get("/application_packet/not_in_packet.html").status_code == 404
    assert client.get("/application_packet/not_in_packet.md").status_code == 404


def test_homepage_and_api_fail_closed_when_future_lock_is_invalid(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def invalid_lock(_root: Path) -> dict[str, object]:
        raise FutureValidationLockError("tampered lock")

    monkeypatch.setattr("website.dashboard.app.future_validation_status", invalid_lock)
    homepage = client.get("/")
    assert homepage.status_code == 503
    page = homepage.get_data(as_text=True)
    assert 'id="future-validation-lock-status">LOCK ERROR<' in page
    assert 'id="future-validation-lock-status">SEALED<' not in page
    api = client.get("/api/final-validation/status")
    assert api.status_code == 503
    assert "tampered lock" in api.get_json()["error"]


def test_learn_page_explains_tradeoff_and_validation_terms(
    client: FlaskClient,
) -> None:
    page = client.get("/overview.html").get_data(as_text=True)
    assert "Why Can a Lower-Accuracy Model Still Matter?" in page
    for term in (
        "False positive",
        "False negative",
        "Pathogenic recall",
        "Benign recall",
        "Balanced accuracy",
        "Macro F1",
        "Development estimate",
        "Opened labels",
        "Sealed test",
        "Final validation",
    ):
        assert term in page
