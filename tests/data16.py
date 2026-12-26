"""Display tables and timestamped JSON transcript interoperability."""

import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path


def check(exercise, convert):
    records = [
        {"cue": 1, "start_ms": 0, "end_ms": 1234, "text": "One & two\n次"},
        {"text": "Final.", "start_ms": 3723004, "cue": 2, "end_ms": 359999999},
    ]
    for src in ["json", "jsonl"]:
        path = "timed16." + src
        lines = [json.dumps(item) for item in records]
        Path(path).write_text(
            json.dumps(records) if src == "json" else "\r\n\r\n".join(lines)
        )
        for dst in ["srt", "vtt"]:
            out = path + "." + dst
            result = exercise(path, out).decode()
            if dst == "srt":
                assert result.startswith(
                    "1\n00:00:00,000 --> 00:00:01,234\nOne & two\n次\n\n"
                )
                assert "2\n01:02:03,004 --> 99:59:59,999" in result
            else:
                assert result.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.234\n")
                assert "01:02:03.004 --> 99:59:59.999" in result
            assert json.loads(exercise(out, out + ".json")) == records
            assert [
                json.loads(x) for x in exercise(out, out + ".jsonl").splitlines()
            ] == records
    Path("short16.json").write_text(
        json.dumps([{"text": "a\r\nb", "start_ms": 41, "end_ms": 50}])
    )
    assert (
        exercise("short16.json", "short16.srt")
        == b"1\n00:00:00,041 --> 00:00:00,050\na\nb\n\n"
    )

    for patch in [
        {"cue": 0},
        {"start_ms": -1},
        {"start_ms": 1.5},
        {"end_ms": 0},
        {"end_ms": 360000000},
        {"end_ms": "1"},
        {"other": 1},
        {"text": 42},
        {"text": ""},
        {"text": "a\n\nb"},
        {"text": "a\r \rb"},
        {"text": "a\n"},
        {"text": "a --> b"},
        {"text": "bad\x00"},
    ]:
        Path("wrongtime16.json").write_text(json.dumps([dict(records[0], **patch)]))
        convert("wrongtime16.json", "wrongtime16.srt", 5)
        assert not Path("wrongtime16.srt").exists()
    for raw in [
        "",
        "[]",
        "null",
        '{"text":"No times"}',
        '{"start_ms":0,"start_ms":1,"end_ms":2,"text":"a"}',
        json.dumps(records[0]) + "\n{",
    ]:
        Path("wrongtime16.jsonl").write_text(raw)
        convert("wrongtime16.jsonl", "wrongtime16.vtt", 5)
        assert not Path("wrongtime16.vtt").exists()

    rows = [
        ["id", "note", "note", ""],
        ["001", "A|B", "**bold**", "<script>x</script>"],
        ["002", "a\r\nb", "三 & deux", 'a,"b"\tc'],
    ]
    for ext, delimiter in [("csv", ","), ("tsv", "\t")]:
        path = "cells16." + ext
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            csv.writer(handle, delimiter=delimiter).writerows(rows)
        doc = ET.fromstring(exercise(path, path + ".html"))
        assert [node.text or "" for node in doc.findall(".//th")] == rows[0]
        assert doc.find(".//script") is None
        assert [node.text for node in doc.findall(".//tbody/tr")[0]] == rows[1]
        row = doc.findall(".//tbody/tr")[1]
        assert row[1].text == "a" and row[1][0].tag == "br" and row[1][0].tail == "b"
        assert row[2].text == rows[2][2] and row[3].text == rows[2][3]
        md = exercise(path, path + ".md").decode()
        assert md.splitlines()[1] == "| --- | --- | --- | --- |"
        assert r"A\|B" in md and r"\*\*bold\*\*" in md
        assert "a<br>b" in md and r"\<script\>" in md and len(md.splitlines()) == 4
        for blob in [
            b"",
            b"one\ntwo" + delimiter.encode() + b"three",
            b'"unterminated',
            b"bad\x00",
            b"\xff",
        ]:
            Path("wrong16." + ext).write_bytes(blob)
            for dst in ("md", "html"):
                convert("wrong16." + ext, "wrong16." + dst, 5)
                assert not Path("wrong16." + dst).exists()
    print(
        "Timed cue JSON/JSONL round trips, invalid timing and escaped CSV/TSV tables OK"
    )
