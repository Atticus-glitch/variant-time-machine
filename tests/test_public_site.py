"""Checks for the small static site deployed to GitHub Pages."""

import importlib.util
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = PROJECT_ROOT / "scripts" / "build_public_site.py"
PACKET_ROOT = PROJECT_ROOT / "application_packet" / "variant_time_machine"


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_public_site", BUILD_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pages_build_is_static_and_contains_the_guided_story(tmp_path: Path) -> None:
    builder = _load_builder()
    output = tmp_path / "site"
    builder.build_public_site(output)

    page = (output / "index.html").read_text(encoding="utf-8")
    assert "Variant Time Machine" in page
    assert "Why V9.1 is not final validation" in page
    assert "Technical results and project files" in page
    assert "Future Validation Lock" in page
    assert "VUS Is Not One Bucket" not in page
    assert "without hiding the tradeoff" not in page
    assert "Practice is useful. It is not the final exam." not in page
    assert "The original dashboard is still here" not in page
    assert "Not medical advice." in page
    assert "{{" not in page
    assert 'href="/' not in page
    for source in PACKET_ROOT.glob("*.md"):
        assert f'href="application_packet/{source.name}"' not in page
    assert (output / "static" / "styles.css").is_file()
    assert (output / "static" / "guided.css").is_file()
    assert (output / "static" / "packet.css").is_file()
    assert (output / "application_packet" / "judge_q_and_a.md").is_file()
    for source in PACKET_ROOT.glob("*.md"):
        assert (output / "application_packet" / f"{source.stem}.html").is_file()
    packet_page = output / "application_packet" / "judge_q_and_a.html"
    assert packet_page.is_file()
    packet_html = packet_page.read_text(encoding="utf-8")
    assert 'class="packet-document"' in packet_html
    assert 'class="packet-qa-item"' in packet_html
    assert 'href="../static/packet.css"' in packet_html
    assert 'href="../#packet"' in packet_html
    assert "{{" not in packet_html
    assert 'href="application_packet/judge_q_and_a.html"' in page
    assert not (output / "app.py").exists()
    assert not (output / "data").exists()
    assert not (output / "outputs").exists()


def test_pages_workflow_builds_only_the_static_site() -> None:
    workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(
        encoding="utf-8"
    )
    assert "python scripts/build_public_site.py --output site" in workflow
    assert "actions/deploy-pages@v4" in workflow
    assert "path: site" in workflow
