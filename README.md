# convert.sh

A local file converter for AI agents, written in Blood.

```sh
convert.sh formats --from csv
convert.sh plan "sales.csv" --to jsonl
convert.sh "sales.csv" --to jsonl
```

One JSON result per invocation. No web service, accounts, external conversion commands or model calls. The executable uses Blood libraries and the system runtime. Version 0.1.0-alpha.2 supports **33 canonical formats and 134 directed pairs**, including output-only formats and byte encodings. Every listed pair has a passing example on macOS arm64.

## Try the alpha

The local macOS arm64 distribution contains a compiled binary named `convert.sh`. Run it directly. The installer and build scripts are shell scripts.

```sh
./dist/convert.sh doctor
./dist/convert.sh formats --from png
./dist/convert.sh plan "photo.png" "photo.webp"
./dist/convert.sh "photo.png" "photo.webp"
```

To install from an extracted distribution, choose one command.

| Command | Scope |
|---|---|
| `./install.sh` | Installs the CLI at `~/.local/bin/convert.sh` |
| `./install.sh --codex` | Installs the CLI and the [convert-sh agent skill](skills/convert-sh/SKILL.md) under `$CODEX_HOME/skills`, defaulting to `~/.codex/skills` |

Run an installer only once. It refuses existing paths. For a custom location set an absolute `PREFIX`. Use the absolute binary path if the target bin directory is absent from PATH. The skill uses a link to the installed executable. Other agents can read the same instructions and use the CLI. For removal, delete only the installed binary and the installed `convert-sh` skill folder.

## Agent interface

- `doctor` reports the version and coverage of this build. `formats` returns canonical inputs and targets. An empty target list indicates an output-only format. `formats --from jpg` resolves aliases.
- `plan INPUT OUTPUT` checks the extension pair, input type and size, and destination availability. It never decodes or writes the file. It does not check free space or promise a successful conversion.
- `INPUT OUTPUT` writes a new file. `INPUT --to EXT` replaces the final extension in the destination name. Paths are case-sensitive on systems that support it. Format labels are case-insensitive.
- JSON is the default for all operational commands. A trailing `--json` is accepted. `--help` and `--version` return text.
- A conversion returns `status`, `engine`, `output`, `bytes` and `note`. Read the note before accepting lossy output. For a batch, plan each file and use separate invocations with distinct output paths.

| Exit | Meaning |
|---:|---|
| 0 | Success, plan or discovery |
| 2 | Invalid usage, format or conversion pair |
| 3 | Filesystem error, non-regular input or size limit |
| 4 | Destination already exists |
| 5 | Unsupported file contents, malformed input or codec limits |
| 6 | No usable text in PDF, DOCX or PPTX |

## Native coverage

| Area | Directions | What to expect |
|---|---:|---|
| Images | 63 | PNG, JPEG, WebP, BMP, QOI, GIF and PPM to each other and to PGM, PBM or farbfeld (.ff) |
| Raw bytes | 42 | BIN, Base64, hex, gzip, zlib, raw DEFLATE and Zstandard to one another |
| Tables | 6 | CSV ↔ TSV, plus either to JSON arrays and JSONL objects |
| JSON | 2 | JSON arrays ↔ JSON Lines |
| Audio | 2 | PCM16 WAV ↔ FLAC, mono or stereo |
| Captions | 2 | Simple SRT ↔ WebVTT |
| Word and PowerPoint | 5 | DOCX and PPTX → TXT or Markdown, TXT → DOCX |
| Workbooks | 6 | XLSX → CSV, TSV, JSON or JSONL, CSV and TSV → XLSX |
| PDF | 4 | PDF → TXT, Markdown, JSON or JSONL |
| Markup and configuration | 2 | Markdown → HTML fragment, TOML → JSON |

Aliases include jpg, b64, markdown, htm, ndjson, gzip, zstd, webvtt and farbfeld. Use bin for unstructured bytes. There is no automatic file upload or fallback installation.

## Working with documents

```sh
convert.sh "accounts.xlsx" --to json
convert.sh "orders.csv" --to xlsx
convert.sh "brief.docx" --to md
convert.sh "deck.pptx" --to txt
convert.sh "paper.pdf" --to jsonl
```

**Excel.** Use JSON for a full workbook. A result looks like `{"sheets":[{"name":"Orders","rows":[["id","qty"],["007","3"]]}]}`. All worksheets, including hidden sheets, are included in workbook order. Each sheet has rectangular rows of strings with missing cells padded to its widest row. Check for sensitive hidden values before sharing. Dates can be serial numbers. Formulas use saved results, which can be stale. A missing or empty formula result returns `uncached_formula`. There is no formula evaluation, number formatting or style reconstruction.

CSV, TSV and JSONL require one worksheet. Multiple sheets return `multiple_sheets`. JSONL uses the first row as unique, nonempty keys. Opening a CSV or TSV in another program can cause formula-like text to be interpreted. When converting a rectangular CSV or TSV to XLSX, the writer stores every field as literal text on Sheet1.

**Word and PowerPoint.** Extract nonempty paragraphs in XML order, including text in table cells. Markdown preserves common Word heading levels and adds slide headings in presentation order. The extractor skips speaker notes, images and document headers and footers. It flattens tables, lists and formatting. Complex shapes, revision markup and alternate content may affect reading order or yield duplicate text. TXT → DOCX creates a plain document with one paragraph per line.

**PDF.** JSON is an array of records like `{"page":1,"text":"Introduction"}`. JSONL writes one record per page. Markdown adds page headings. Page numbering starts at 1 and includes empty pages. When no page has usable text the command exits with code 6 and writes nothing. The new structured and Markdown exports allow up to 64 MiB of decoded streams and 16 MiB of raw text. Check the source visually before relying on extracted text.

**Office package limits.** The reader supports common ZIP-based OOXML files with conventional part locations, UTF-8 XML and internal relationships. It never follows external links. Encrypted documents, legacy binary files and full layout rendering are unsupported. The reader limits input to 8 MiB, 4,096 parts, 16 MiB per part and 64 MiB total expanded data. Worksheet limits are 100,000 rows, 16,384 columns and 500,000 cells after padding, with up to 16 MiB of cell values per sheet. The writer accepts up to 32,767 UTF-16 units per cell and limits generated document or worksheet XML to about 16 MiB.

## Limits worth checking

- This development build was tested on Apple Silicon. Use trusted files. There is no sandbox, signature or notarization for public distribution. Conversion is in memory. Maximum input is 64 MiB for audio, images and PDFs and 8 MiB otherwise. Decoded audio and decompressed streams are capped at 64 MiB. Peak RAM can exceed these limits.
- The CLI creates outputs exclusively with private permissions and refuses final-component input symlinks. Parent directories must already exist. Interruption or disk failure during a write may leave an incomplete new file. Verify contents before deleting any originals.
- Raster conversion uses 8-bit channels and at most 16,777,216 pixels. It takes the first frame and ignores orientation, metadata and color profiles. JPEG is lossy at quality 90. JPEG and Netpbm require opaque input. GIF output is exact and limited to a representable palette of at most 256 colors. PBM thresholds luminance at 128. PGM writes grayscale. Farbfeld expands each channel to 16 bits.
- Simple PCM16 audio only, up to 384 kHz. Audio tags are omitted. PDF extraction is limited to compatible text streams without OCR or complete font mapping. Review the text.
- CSV and TSV to JSON or JSONL require unique nonempty headers and uniform row widths. All cell values are strings. JSONL skips blank lines. TOML dates, times and nonfinite floats become strings. Captions require full hour timestamps, numeric or absent identifiers, and simple text. Layout settings are unsupported.
- No MP4, Office layout, 3D, general archive extraction or external media engine is included in this build. Track progress with [ROADMAP.md](ROADMAP.md).

## Build from source

The build uses [Blood v0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), a locked package graph and Clang. The first package fetch requires network access. On the development Mac, Apple Clang 16 failed to link. Homebrew LLVM 20 worked.

```sh
export PATH="/opt/homebrew/opt/llvm@20/bin:$PATH"
export CC=/opt/homebrew/opt/llvm@20/bin/clang
./scripts/build.sh
python3 -m pip install -r tests/requirements.txt  # in a test virtual environment
python3 tests/verify.py
```

The build runs type checking, lint and Blood tests. The independent test harness uses Python 3, the Office libraries in `tests/requirements.txt`, FFmpeg and zstd for fixtures and reference decoding. It runs the converter with an empty executable search path, compares actual coverage to the CLI registry and tests installation under a temporary prefix. The archive includes the [upstream notices](notices/).

The project uses the [MIT license](LICENSE).
