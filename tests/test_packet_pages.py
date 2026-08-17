"""Checks for polished application-packet document rendering."""

from website.dashboard.packet_pages import render_markdown


def test_renderer_escapes_html_and_limits_link_destinations() -> None:
    markdown = r"""# Safety Check

<script>alert('unsafe')</script>

[Balanced](https://example.test/a_(b))
[Unsafe](javascript:alert(1))
[Network path](//untrusted.example/path)
[Backslash path](/\untrusted.example/path)
"""

    title, body = render_markdown(markdown)

    assert title == "Safety Check"
    assert "&lt;script&gt;alert(&#x27;unsafe&#x27;)&lt;/script&gt;" in body
    assert 'href="https://example.test/a_(b)"' in body
    assert 'href="javascript:' not in body
    assert 'href="//untrusted.example' not in body
    assert "untrusted.example/path" not in body
    assert body.count('href="#"') == 3


def test_renderer_formats_tables_and_code_blocks() -> None:
    markdown = """# Structured Document

| Item | Value |
| --- | --- |
| Status | Frozen |

```bash
python -m pytest
```
"""

    _, body = render_markdown(markdown)

    assert "<table>" in body
    assert "<th>Item</th>" in body
    assert "<td>Frozen</td>" in body
    assert '<code class="language-bash">python -m pytest</code>' in body
