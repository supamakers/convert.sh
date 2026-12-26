"""OpenDocument text and presentation fixtures with optional independent writers."""

import shutil
import subprocess
import zipfile
from pathlib import Path


def package(path, body, kind="text", encrypted=False):
    mime = f"application/vnd.oasis.opendocument.{kind}"
    encryption = "<manifest:encryption-data/>" if encrypted else ""
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("mimetype", mime)
        book.writestr(
            "META-INF/manifest.xml",
            '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">'
            f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{mime}"/>'
            '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml">'
            f"{encryption}</manifest:file-entry></manifest:manifest>",
        )
        book.writestr(
            "content.xml",
            '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
            'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
            'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0">'
            "<office:automatic-styles><text:p>skip</text:p></office:automatic-styles>"
            f"<office:body><office:{kind}>{body}</office:{kind}></office:body></office:document-content>",
            compress_type=zipfile.ZIP_DEFLATED,
        )


def check(exercise, convert):
    package(
        "report15.odt",
        '<text:h text:outline-level="2">North &amp; South</text:h>'
        '<text:p>One<text:s text:c="3"/><text:span>two</text:span><text:tab/>三'
        "<office:annotation><text:p>Internal</text:p></office:annotation>"
        "<text:line-break/>&lt;test&gt;</text:p>"
        "<text:tracked-changes><text:p>deleted</text:p></text:tracked-changes>",
    )
    assert exercise("report15.odt", "odt15.txt").decode() == (
        "North & South\nOne   two\t三\n<test>\n"
    )
    assert exercise("report15.odt", "odt15.md").decode() == (
        "## North \\& South\n\nOne   two\t三  \n\\<test\\>\n\n"
    )
    package(
        "deck15.odp",
        '<draw:page><draw:frame presentation:class="title"><draw:text-box>'
        "<text:p>Intro</text:p></draw:text-box></draw:frame>"
        "<presentation:notes><text:p>private</text:p></presentation:notes></draw:page>"
        "<draw:page><draw:frame><draw:text-box><text:p>Last</text:p></draw:text-box>"
        "</draw:frame></draw:page>",
        "presentation",
    )
    assert exercise("deck15.odp", "odp15.txt") == b"Slide 1\nIntro\n\nSlide 2\nLast\n\n"
    assert (
        exercise("deck15.odp", "odp15.md")
        == b"## Slide 1\n\n### Intro\n\n## Slide 2\n\nLast\n\n"
    )
    package("excess.odt", '<text:p>Too<text:s text:c="10000000"/>many</text:p>')
    package("wrong.odp", "<text:p>Wrong type</text:p>")
    package("encrypted.odt", "<text:p>hidden</text:p>", encrypted=True)
    package("zero15.odp", "<draw:page/>", "presentation")
    package("malformed.odt", "<text:p>unclosed")
    for name in [
        "excess.odt",
        "wrong.odp",
        "encrypted.odt",
        "zero15.odp",
        "malformed.odt",
    ]:
        convert(name, "unwritten15.md", 6 if name == "zero15.odp" else 5)
        assert not Path("unwritten15.md").exists()
    if shutil.which("textutil"):
        subprocess.run(
            [
                "textutil",
                "-convert",
                "odt",
                "-stdin",
                "-format",
                "txt",
                "-inputencoding",
                "UTF-8",
                "-output",
                "mac15.odt",
            ],
            input="Testing\nRésumé\n".encode(),
            check=True,
            timeout=15,
        )
        assert exercise("mac15.odt", "mac15.txt").decode() == "Testing\nRésumé\n"
    try:
        from odf import draw, text
        from odf.opendocument import OpenDocumentPresentation
    except ImportError:
        pass
    else:
        deck = OpenDocumentPresentation()
        page = draw.Page(masterpagename="Default")
        box = draw.TextBox()
        box.addElement(text.P(text="München"))
        frame = draw.Frame()
        frame.addElement(box)
        page.addElement(frame)
        deck.presentation.addElement(page)
        deck.save("independent15.odp")
        assert (
            exercise("independent15.odp", "independent15.txt").decode()
            == "Slide 1\nMünchen\n\n"
        )
    print("ODT and ODP body text, slide order, whitespace and package errors OK")
