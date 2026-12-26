"""Inspect XHTML structure and verify passive, ordered HTML export."""

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def check(exercise, convert):
    Path("format15.md").write_text(
        """# 読書
A **bold** and *quiet* note with `x < y`.

- A
- B
  - child

1. First
2. Second

> A [label](https://example.invalid/target) & text

```python
# stays here
x = '<img/>'
```

# Closing
Final.
"""
    )
    exercise("format15.md", "format15.epub")
    with zipfile.ZipFile("format15.epub") as z:
        doc = ET.fromstring(z.read("EPUB/text.xhtml"))
        assert doc.find(".//{*}strong").text == "bold"
        assert doc.find(".//{*}em").text == "quiet"
        assert doc.find(".//{*}p/{*}code").text == "x < y"
        assert doc.find(".//{*}ul/{*}li/{*}ul/{*}li").text == "child"
        assert len(doc.findall(".//{*}ol/{*}li")) == 2
        assert "A label & text" in "".join(doc.find(".//{*}blockquote").itertext())
        assert doc.find(".//{*}pre/{*}code").text == "# stays here\nx = '<img/>'\n"
        assert doc.find(".//{*}a") is None
    markup = exercise("format15.epub", "format15.html")
    page = ET.fromstring(markup)
    assert [node.text for node in page.findall("./body/section/h1")] == [
        "読書",
        "Closing",
    ]
    assert page.find(".//pre/code").text == "# stays here\nx = '<img/>'\n"
    assert b"example.invalid" not in markup

    def edited(content):
        with zipfile.ZipFile("format15.epub") as source, zipfile.ZipFile(
            "edited15.epub", "w"
        ) as dest:
            for entry in source.infolist():
                dest.writestr(
                    entry,
                    (
                        content
                        if entry.filename == "EPUB/text.xhtml"
                        else source.read(entry)
                    ),
                )

    edited(
        """<html><head><title>skip</title></head><body onload="skip">
        <script>skip</script><p hidden="">skip</p><div aria-hidden="true">skip</div>
        <nav>skip</nav><iframe>skip</iframe><style>skip</style><svg>skip</svg>
        <p class="skip">Text &amp; <a href="skip"><em onclick="skip">safe</em></a></p>
        <img src="skip"/><br/><hr/><p><![CDATA[<img src="test"/>]]></p>
        <table><tr><td>cell</td></tr></table></body></html>"""
    )
    safe = exercise("edited15.epub", "edited15.html")
    assert b"skip" not in safe
    parsed = ET.fromstring(safe)
    assert parsed.find(".//p/em").text == "safe"
    assert parsed.find(".//img") is None
    assert '<img src="test"/>' in "".join(parsed.itertext())
    assert parsed.find(".//table/tr/td").text == "cell"
    edited("<html><body><p>cut")
    convert("edited15.epub", "invalid15.html", 5)
    assert not Path("invalid15.html").exists()
    print(
        "Markdown chapter markup, nested lists, fenced code and filtered EPUB HTML OK"
    )
