"""Validate UTF-8 FB2 body order and escaping across three text outputs."""

import xml.etree.ElementTree as ET
from pathlib import Path


def check(exercise, convert):
    source = """<?xml version="1.0" encoding="utf-8"?>
<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0"
 xmlns:l="http://www.w3.org/1999/xlink">
<description><title-info><book-title>omit</book-title></title-info></description>
<body>
  <title><p>世界 &amp; мир</p></title>
  <section id="omit">
    <title><p>A chapter</p></title>
    <p>Read <emphasis>this <strong>first</strong></emphasis> &amp; <a l:href="https://example.invalid/omit">next</a>.</p>
    <image l:href="#omit"/>
    <script>omit</script>
    <p hidden="yes">omit</p>
    <p><![CDATA[<img src="x"/> [link](url)]]></p>
    <section><title><p>Verse</p></title>
      <poem><stanza><v>One</v><v>Two</v></stanza><text-author>Author</text-author></poem>
      <empty-line/><subtitle>End</subtitle>
    </section>
  </section>
</body>
<body name="notes"><section><p>Note <sup>1</sup></p></section></body>
<binary id="omit" content-type="image/png">b21pdA==</binary>
</FictionBook>"""
    Path("story15.fb2").write_bytes(b"\xef\xbb\xbf" + source.encode())
    txt = exercise("story15.fb2", "story15.txt").decode()
    assert (
        txt
        == '世界 & мир\nA chapter\nRead this first & next.\n<img src="x"/> [link](url)\nVerse\nOne\nTwo\nAuthor\n\nEnd\nNote 1\n'
    )
    md = exercise("story15.fb2", "story15.md").decode()
    assert md.startswith("# 世界 \\& мир\n\n## A chapter\n")
    assert "### Verse" in md and "#### End" in md
    assert r"\[link\]\(url\)" in md and r"\<img" in md
    html = exercise("story15.fb2", "story15.html")
    doc = ET.fromstring(html)
    assert len(doc.findall("./body/section")) == 2
    assert doc.find(".//h2").text == "A chapter"
    assert doc.find(".//em/strong").text == "first"
    assert doc.find(".//sup").text == "1"
    assert b"omit" not in html and b"b21pdA==" not in html
    assert doc.find(".//img") is None and doc.find(".//a") is None

    # Local names also work when FictionBook elements use a prefix.
    Path("prefix15.fb2").write_text(
        '<fb:FictionBook xmlns:fb="http://www.gribuser.ru/xml/fictionbook/2.0"><fb:body><fb:section><fb:p>ok</fb:p></fb:section></fb:body></fb:FictionBook>'
    )
    assert exercise("prefix15.fb2", "prefix15.txt") == b"ok\n"
    for malformed in [
        b"<html><body><p>Wrong root</p></body></html>",
        b"<FictionBook><description/></FictionBook>",
        b"<FictionBook><body><p>x</body></FictionBook>",
        b"<FictionBook><body><p>\xff</p></body></FictionBook>",
        b"<!DOCTYPE FictionBook>" + source.encode(),
        b"<FictionBook><body>"
        + b"<section>" * 128
        + b"<p>x</p>"
        + b"</section>" * 128
        + b"</body></FictionBook>",
        b"<FictionBook><body><p>outer<p>inner</p></p></body></FictionBook>",
    ]:
        Path("invalid15.fb2").write_bytes(malformed)
        convert("invalid15.fb2", "fb-error15.html", 5)
        assert not Path("fb-error15.html").exists()
    Path("empty15.fb2").write_text(
        "<FictionBook><body><section><image/></section></body></FictionBook>"
    )
    assert convert("empty15.fb2", "fb-empty15.html", 6)["status"] == "no_usable_text"
    assert not Path("fb-empty15.html").exists()
    print(
        "FB2 headings, poetry, note bodies, inline HTML, omitted media and XML bounds OK"
    )
