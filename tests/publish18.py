"""Flat ODF, Pandoc's document AST and table reflow."""
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

from legacy18 import word, slidefile


def check(exercise, convert):
    def roundtrip(src, dst, expected="Seaside"):
        name = "bridge18-" + src + "." + dst
        raw = exercise("bridge18." + src, name)
        if dst == "xml":
            xml = ET.fromstring(raw)
            assert xml.tag == "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}document"
            assert expected in "".join(xml.itertext())
            return
        if dst == "json":
            doc = json.loads(raw)
            assert doc["pandoc-api-version"] == [1, 23, 1]
            assert expected in json.dumps(doc["blocks"])
            if shutil.which("pandoc"):
                text = subprocess.check_output(["pandoc", "-f", "json", "-t", "plain", name])
                assert expected.encode() in text
            return
        convert(name, name + ".txt")
        assert expected in Path(name + ".txt").read_text(), (src, dst)

    Path("bridge18.txt").write_text("Seaside Café\nWith & without <tags>\n")
    Path("bridge18.md").write_text("# Seaside\n\n**Bold** and *slanted* text\n")
    Path("bridge18.doc").write_bytes(word())
    Path("bridge18.ppt").write_bytes(slidefile())
    for dst in ("pdf", "html", "odt", "docx", "epub", "fb2", "rtf"):
        convert("bridge18.txt", "bridge18." + dst)
    roundtrip("pdf", "mobi")
    for src in ("txt","pdf","doc","ppt","html","odt","docx","epub","fb2","rtf"):
        roundtrip(src, "xml")
    Path("bridge18.xml").write_bytes(Path("bridge18-txt.xml").read_bytes())
    for dst in ("docx","odt","epub","fb2","html","rtf","pdf"):
        roundtrip("xml", dst)
    for src in ("docx","fb2","html","rtf","md"):
        roundtrip(src, "json")
    sample = Path("bridge18-md.json").read_bytes()
    if shutil.which("pandoc"):
        sample = subprocess.check_output(["pandoc", "-f", "markdown", "-t", "json", "bridge18.md"])
    Path("bridge18.json").write_bytes(sample)
    for dst in ("docx","epub","fb2","html","md","odt","pdf","pptx","rtf"):
        roundtrip("json", dst)
    assert "<strong>Bold</strong>" in Path("bridge18-json.html").read_text()
    for src, sep in [("csv", ","), ("tsv", "\t")]:
        Path("bridge18." + src).write_text(f'id{sep}label\n001{sep}"Seaside & sky"\n')
        for dst in ("docx","epub","fb2","odt","pptx","rtf"):
            roundtrip(src, dst)
    for src in ("epub","fb2"):
        roundtrip(src, "pptx")
    for suffix, bad in [
        ("xml", "<document><body><text><p>x</p></text></body></document>"),
        ("json", '[{"a":1}]'),
        ("json", '{"pandoc-api-version":[1,23,1],"meta":{},"blocks":[{"t":"Unknown","c":[]}]}'),
        ("csv", "k,v\n1\n"),
    ]:
        Path("reject18." + suffix).write_text(bad)
        convert("reject18." + suffix, "reject18.docx", 5)
        assert not Path("reject18.docx").exists()
    print("Flat ODF, Pandoc JSON, ebook slides and tabular document exports OK")
