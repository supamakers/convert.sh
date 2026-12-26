# convert.sh

A local file converter for AI agents, written in Blood.

```sh
convert.sh formats --from csv
convert.sh plan "sales.csv" --to jsonl
convert.sh "sales.csv" --to jsonl
```

One JSON result per invocation. No web service, accounts, external conversion commands or model calls. The executable uses Blood libraries and the system runtime. Version 0.1.0-alpha.6 supports **49 canonical formats and 262 directed pairs**, including output-only formats and byte encodings. Every listed pair has a passing example on macOS arm64.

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
- `INPUT OUTPUT` writes a new file. `INPUT --to EXT` replaces the final extension in the destination name. Recognized compound TAR suffixes are replaced as a unit. Paths are case-sensitive on systems that support it. Format labels are case-insensitive.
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
| Images | 122 | PNG, JPEG, WebP, BMP, QOI, GIF, PPM, TGA, ICO and farbfeld (.ff) to each other and to PGM or PBM. SVG to all 12 outputs |
| Archives | 16 | ZIP, TAR, TGZ and TZST to one another, plus TXZ input |
| Raw bytes | 42 | BIN, Base64, hex, gzip, zlib, raw DEFLATE and Zstandard to one another |
| Tables | 6 | CSV ↔ TSV, plus either to JSON arrays and JSONL objects |
| JSON | 2 | JSON arrays ↔ JSON Lines |
| Audio | 12 | WAV, FLAC, AIFF and AU to each other, signed 16-bit or 24-bit PCM |
| Video | 5 | Y4M ↔ FFV1 v3 Matroska (.mkv), Y4M ↔ H.264 MP4, FFV1 MKV → H.264 MP4 |
| Compressed audio | 37 | MP3 and AAC decoding and encoding, MP4 audio extraction, AAC ↔ M4A |
| Video container | 1 | MP4 → MKV with H.264 and optional AAC-LC |
| Captions | 2 | Simple SRT ↔ WebVTT |
| Word and PowerPoint | 5 | DOCX and PPTX → TXT or Markdown, TXT → DOCX |
| Workbooks | 6 | XLSX → CSV, TSV, JSON or JSONL, CSV and TSV → XLSX |
| PDF | 4 | PDF → TXT, Markdown, JSON or JSONL |
| Markup and configuration | 2 | Markdown → HTML fragment, TOML → JSON |

Aliases include aif, snd, jpg, b64, markdown, htm, ndjson, gzip, zstd, webvtt and farbfeld. Use bin for unstructured bytes. There is no automatic file upload or fallback installation.

## Archives and graphics

```sh
convert.sh "logs.zip" --to tar.gz
convert.sh "backup.tar.xz" --to zip
convert.sh "mark.svg" --to png
convert.sh "icon.png" --to ico
```

Archive conversions rebuild regular files and directories in memory. No member is extracted to disk. Use ZIP (stored or deflated), TAR, TGZ (.tar.gz) or TZST (.tar.zst). TXZ (.tar.xz) is input only. Use plain .gz and .zst for single byte streams. The converter normalizes paths, drops timestamps, permissions and other attributes, and rejects links, conflicting entries and unsafe paths. Keep the original for backups and executable files. Limits are 4,096 entries and 64 MiB for the input, expanded contents, rebuilt archive and output separately. TAR headers and padding count toward the TAR limit.

SVG input uses intrinsic dimensions or the viewBox. Paths, shapes, groups, transforms, inline styling and linear gradients are supported. Text, embedded images, stylesheet elements, scripts, masks, filters and external references are outside this subset. Unsupported styling and very complex drawings can render incompletely. Inspect the result. ICO uses one embedded PNG up to 256 × 256. TGA reads uncompressed 24-bit RGB and 32-bit RGBA and writes 32-bit RGBA. Farbfeld input rounds 16-bit samples to 8 bits.

## MP3, AAC and MP4

```sh
convert.sh "interview.mp3" --to wav
convert.sh "lecture.mp4" --to m4a
convert.sh "recording.wav" --to m4a
convert.sh "clip.mp4" --to mkv
convert.sh "recording.wav" --to mp3
convert.sh "frames.y4m" --to mp4
```

| Input | Output | Operation |
|---|---|---|
| MP3 | WAV, FLAC, AU, AIFF | Decode MPEG Layer III to 16-bit mono or stereo, honoring supported delay and padding tags |
| AAC, M4A, MP4 | WAV, FLAC, AU, AIFF | Decode one AAC-LC audio track to 16-bit mono or stereo, omitting video |
| MP3, WAV, FLAC, AU, AIFF | AAC, M4A | Lossy AAC-LC encoding at a target of up to 80 kbit/s per channel. 24-bit PCM is reduced to 16 bits first |
| MP4 | M4A, AAC | Extract one AAC track without re-encoding. All other tracks are omitted |
| AAC ↔ M4A | Corresponding audio container | Copy AAC packets unchanged |
| WAV, FLAC, AU, AIFF, AAC, M4A, MP4 | MP3 | Experimental 320 kbit/s MPEG-1 Layer III. MP4 uses one AAC track and omits video |
| Y4M or FFV1 MKV | MP4 | Encode silent H.264 video |
| MP4 | Y4M | Decode silent H.264 in presentation order |
| MP4 | MKV | Copy H.264 video and optional AAC-LC audio without re-encoding |

The MP3 encoder accepts mono or stereo at 32, 44.1 or 48 kHz. It reduces 24-bit PCM to 16 bits. This first implementation uses long blocks and a fixed bitrate. It passes synthetic tone, noise, channel separation and gapless length checks. Broadband material can have audible distortion. Keep the source and audition the result before use.

Use M4A when trimming matters. Raw AAC uses ADTS framing and cannot preserve gapless edits. Re-encoding MP3 adds another lossy generation. Exporting decoded audio to FLAC preserves the decoded samples. It cannot recover detail lost during earlier compression.

These routes process files up to 64 MiB in memory, with a separate 64 MiB limit for decoded PCM. Use ordinary nonfragmented MP4 or M4A files with at most one audio track. Encrypted files and arbitrary codecs are unsupported. MP4 video encoding and decoding use the same silent, constant-rate YUV420 limits detailed below. Encoded files can be large. Conversions omit tags and chapter metadata. A successful plan checks paths, limits and suffixes. The decoder validates the contents during conversion.

MP4 → MKV requires an unrotated AVC video track. Presentation times are rounded to milliseconds. Readers can expose the initial AAC encoder delay as samples with negative timestamps. Check alignment on the presentation timeline. The resulting AVC file cannot be passed to the FFV1-only MKV → Y4M route.

## Lossless media

```sh
convert.sh "recording.aiff" --to flac
convert.sh "master.flac" --to wav
convert.sh "frames.y4m" --to mkv
convert.sh "archive.mkv" --to y4m
```

Conversions between WAV, AIFF, AU and FLAC preserve integer samples, bit depth, channel count and sample rate. Inputs must be mono or stereo with a whole-number rate up to 384 kHz. Supported profiles include classic PCM WAV, common PCM WAVE_FORMAT_EXTENSIBLE layouts, FLAC, uncompressed AIFF and signed linear PCM AU. Tags, cues and other metadata are omitted. There is no resampling, float PCM or AIFF-C support.

All 12 lossless routes stream in bounded blocks. Input files and decoded PCM are limited to **2 GiB each**. The reader checks input size and identity before and after conversion. It accepts up to 65,536 RIFF or IFF chunks. FLAC decoding validates frame order, frame checksums and the complete sample count and audio signature when present. It accepts up to 4,096 metadata blocks within a 16 MiB header and uses a sliding 2 MiB frame search window. Leave the source unchanged and wait for the final success report before using the output.

The Y4M ↔ MKV pair is for short, silent clips. The writer encodes lossless FFV1 v3 keyframes with slice checksums. The reader also accepts compatible FFmpeg FFV1 v3 streams with inter frames. It rejects extra tracks, so attempting to convert a movie with audio fails before writing. A successful plan only checks the extension pair and file constraints. The codec and timing checks run during conversion.

- Use progressive, square-pixel, 8-bit planar 4:2:0 video with even dimensions of 16–4,096 pixels per axis. Y4M requires explicit `Ip`, `C420jpeg` or `C420`, and plain frame markers. The output assumes square pixels and JPEG chroma placement. Color, aspect and other metadata can be lost. Some readers warn that the FFV1 sample aspect ratio is unspecified.
- Use integer rates from 1 to 120 fps, or multiples of 1000/1001 up to 120000/1001. Each packet timestamp is rounded independently to milliseconds. The Matroska reader requires a finite segment, one video track numbered 1, default frame duration, a millisecond time base, and unlaced SimpleBlocks on the expected timeline starting at zero. Variable frame rates and live streams are unsupported.
- Both the input and output video files must fit in 64 MiB with at most 10,000 frames. This build uses in-memory buffers. A compressed clip can exceed the limit when decoded.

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

- This development build was tested on Apple Silicon. Use trusted files. There is no sandbox, signature or notarization for public distribution. Maximum input is 2 GiB on the 12 lossless audio routes, 64 MiB on other audio, video, image, archive and PDF routes, and 8 MiB otherwise. Decoded audio on MPEG routes and expanded byte streams are capped at 64 MiB. Peak RAM can exceed these limits.
- The CLI creates outputs exclusively with private permissions and refuses final-component input symlinks. Parent directories must already exist. Interruption or disk failure during a write may leave an incomplete new file. Verify contents before deleting any originals.
- Raster conversion uses 8-bit channels and at most 16,777,216 pixels. It takes the first frame and ignores orientation, metadata and color profiles. JPEG is lossy at quality 90. JPEG and Netpbm require opaque input. GIF output is exact and limited to a representable palette of at most 256 colors. PBM thresholds luminance at 128. PGM writes grayscale. Farbfeld expands each channel to 16 bits.
- PDF extraction is limited to compatible text streams without OCR or complete font mapping. Review the text.
- CSV and TSV to JSON or JSONL require unique nonempty headers and uniform row widths. All cell values are strings. JSONL skips blank lines. TOML dates, times and nonfinite floats become strings. Captions require full hour timestamps, numeric or absent identifiers, and simple text. Layout settings are unsupported.
- No Office layout, 3D, general archive extraction or external media engine is included in this build. Track progress with [ROADMAP.md](ROADMAP.md).

## Build from source

The build uses [Blood v0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), a locked package graph and Clang. The first package fetch requires network access. On the development Mac, Apple Clang 16 failed to link. Homebrew LLVM 20 worked.

```sh
export PATH="/opt/homebrew/opt/llvm@20/bin:$PATH"
export CC=/opt/homebrew/opt/llvm@20/bin/clang
./scripts/build.sh
python3 -m pip install -r tests/requirements.txt  # in a test virtual environment
python3 tests/verify.py
python3 tests/streaming.py
```

The build runs type checking, lint and Blood tests. The independent test harness uses Python 3, the Office libraries in `tests/requirements.txt`, FFmpeg (with libx264 and libmp3lame), FFprobe and zstd for fixtures and reference decoding. It runs the converter with an empty executable search path, compares actual coverage to the CLI registry and tests installation under a temporary prefix. The separate POSIX streaming suite needs about 750 MiB of temporary storage. It verifies sample hashes across large conversions and tests cleanup after a write failure. The archive includes the [upstream notices](notices/).

The project uses the [MIT license](LICENSE). See the [Bloodmpeg source notes](vendor/README.md) for third-party code, version pins and local adaptations.
