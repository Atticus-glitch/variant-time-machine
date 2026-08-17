#!/usr/bin/env python3
"""Build the small static site published to GitHub Pages."""

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from website.dashboard.packet_pages import render_packet_page  # noqa: E402

TEMPLATE_PATH = PROJECT_ROOT / "website" / "dashboard" / "templates" / "index.html"
STATIC_SOURCE = PROJECT_ROOT / "website" / "dashboard" / "static"
PACKET_SOURCE = PROJECT_ROOT / "application_packet" / "variant_time_machine"
LOCK_PATH = (
    PROJECT_ROOT / "outputs" / "final_validation" / "future_validation_lock.json"
)
REPOSITORY_URL = "https://github.com/Atticus-glitch/variant-time-machine"

PUBLIC_DETAIL_LINKS = {
    "/v8_results.html": (
        f"{REPOSITORY_URL}/blob/main/research/ai-temporal-v8-results.md"
    ),
    "/v9_results.html": f"{REPOSITORY_URL}/blob/main/research/v9_1-results.md",
    "/v9_tradeoff.html": "application_packet/v8_vs_v9_1_tradeoff.html",
    "/v9_training.html": f"{REPOSITORY_URL}/blob/main/research/v9_1-results.md",
    "/model_versions.html": f"{REPOSITORY_URL}/tree/main/outputs/model_registry",
    "/v9_explorer.html": f"{REPOSITORY_URL}/tree/main/outputs/v9_1_development",
    "/historical_variants.html": f"{REPOSITORY_URL}/blob/main/docs/methods.md",
    "/prediction_explorer.html": (
        f"{REPOSITORY_URL}/blob/main/research/v8-error-analysis.md"
    ),
    "/v8_review.html": f"{REPOSITORY_URL}/blob/main/research/v8-ai-assisted-review.md",
    "/version_history.html": f"{REPOSITORY_URL}/blob/main/docs/clinvar-api.md",
    "/pilot_results.html": f"{REPOSITORY_URL}/blob/main/research/pilot-results.md",
    "/research_timeline.html": "application_packet/project_timeline.html",
    "/historical_dataset.html": (
        f"{REPOSITORY_URL}/blob/main/research/clinvar-data-plan.md"
    ),
    "/overview.html#model-terms": (
        f"{REPOSITORY_URL}/blob/main/website/dashboard/overview.html#L58"
    ),
    "/api/v9-1/download/same_record_comparisons.csv": (
        f"{REPOSITORY_URL}/blob/main/outputs/v9_1_development/"
        "same_record_comparisons.csv"
    ),
    "/api/v9-1/download/bootstrap_intervals.json": (
        f"{REPOSITORY_URL}/blob/main/outputs/v9_1_development/bootstrap_intervals.json"
    ),
    "/api/v9-1/download/feature_ablation.csv": (
        f"{REPOSITORY_URL}/blob/main/outputs/v9_1_development/feature_ablation.csv"
    ),
    "/api/v9-1/download/feature_audit.json": (
        f"{REPOSITORY_URL}/blob/main/outputs/v9_1_development/feature_audit.json"
    ),
    "/api/v9-1/download/run_manifest.json": (
        f"{REPOSITORY_URL}/blob/main/outputs/v9_1_development/run_manifest.json"
    ),
    "/api/v8/download/v8_protocol_audit.json": (
        f"{REPOSITORY_URL}/blob/main/outputs/evaluations/frozen/v8_protocol_audit.json"
    ),
}


def _render_public_home() -> str:
    """Render the Flask home template as a static public document."""
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    status = str(lock["final_validation_status"])
    message = (
        "V9.1 is frozen as an internal-development candidate. No independent final "
        "validation has been completed. The project is waiting for a genuinely "
        "unopened January 2027-or-later ClinVar snapshot."
    )
    warning = (
        "Changing the model after inspecting future labels invalidates the sealed test."
    )
    page = TEMPLATE_PATH.read_text(encoding="utf-8")
    page = page.replace(
        "{{ url_for('static', filename='styles.css') }}", "static/styles.css"
    )
    page = page.replace(
        "{{ url_for('static', filename='guided.css') }}", "static/guided.css"
    )
    page = page.replace("{{ future_validation_status }}", status)
    page = page.replace("{{ future_validation_message }}", message)
    page = page.replace("{{ future_validation_warning }}", warning)
    page = page.replace('href="/application_packet/', 'href="application_packet/')
    for local_path, public_url in PUBLIC_DETAIL_LINKS.items():
        page = page.replace(f'href="{local_path}"', f'href="{public_url}"')
    if "{{" in page or 'href="/' in page:
        raise ValueError(
            "Public home still contains a Flask placeholder or local route."
        )
    return page


def build_public_site(output_dir: Path) -> None:
    """Write the public Pages artifact without copying local dashboard tools or data."""
    if output_dir.exists():
        shutil.rmtree(output_dir)
    (output_dir / "static").mkdir(parents=True)
    (output_dir / "application_packet").mkdir()
    (output_dir / "index.html").write_text(_render_public_home(), encoding="utf-8")
    for filename in ("styles.css", "guided.css", "packet.css"):
        shutil.copy2(STATIC_SOURCE / filename, output_dir / "static" / filename)
    for document in PACKET_SOURCE.glob("*.md"):
        shutil.copy2(document, output_dir / "application_packet" / document.name)
        page = render_packet_page(
            document,
            stylesheet_href="../static/packet.css",
            home_href="../#packet",
            raw_href=document.name,
        )
        (output_dir / "application_packet" / f"{document.stem}.html").write_text(
            page, encoding="utf-8"
        )
    (output_dir / ".nojekyll").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "site",
        help="Directory for the generated Pages artifact.",
    )
    args = parser.parse_args()
    build_public_site(args.output.resolve())
