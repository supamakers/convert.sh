# convert.sh

A local file converter for AI agents, written in Blood.

```sh
convert.sh formats --from csv
convert.sh plan "sales.csv" --to jsonl
convert.sh "sales.csv" --to jsonl
```

One JSON result per invocation. No web service, accounts, external conversion commands or model calls. The executable uses Blood libraries and the system runtime. Version 0.1.0-alpha.8 supports **55 canonical formats and 308 directed pairs**, including output-only formats and byte encodings. Every listed pair has a passing example on macOS arm64.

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
| Video | 6 | Y4M ↔ MKV, Y4M ↔ MP4, MOV → Y4M, MKV → MP4 with optional AAC |
| Compressed audio | 51 | MP3 and AAC decoding and encoding, MP4/MOV/MKV audio extraction, AAC ↔ M4A |
| Video container | 3 | MP4 or MOV → MKV, MOV → MP4 with H.264 and optional AAC-LC |
| WebM, IVF and Opus | 21 | WebM, IVF and Y4M interchange, Opus extraction from WebM and audio conversion from both WebM and Ogg Opus |
| HEVC | 2 | Raw H.265 Annex B ↔ Y4M |
| Ebooks | 6 | TXT → EPUB, EPUB → TXT, Markdown, JSON, JSONL or DOCX |
| Captions | 2 | Simple SRT ↔ WebVTT |
| Word and PowerPoint | 5 | DOCX and PPTX → TXT or Markdown, TXT → DOCX |
| Workbooks | 6 | XLSX → CSV, TSV, JSON or JSONL, CSV and TSV → XLSX |
| PDF | 4 | PDF → TXT, Markdown, JSON or JSONL |
| Markup and configuration | 2 | Markdown → HTML fragment, TOML → JSON |

Aliases include aif, snd, jpg, b64, markdown, htm, ndjson, gzip, zstd, webvtt, farbfeld, h265 and 265. Use bin for unstructured bytes. There is no automatic file upload or fallback installation.

## Archives and graphics

```sh
convert.sh "logs.zip" --to tar.gz
convert.sh "backup.tar.xz" --to zip
convert.sh "mark.svg" --to png
convert.sh "icon.png" --to ico
```

Archive conversions rebuild regular files and directories in memory. No member is extracted to disk. Use ZIP (stored or deflated), TAR, TGZ (.tar.gz) or TZST (.tar.zst). TXZ (.tar.xz) is input only. Use plain .gz and .zst for single byte streams. The converter normalizes paths, drops timestamps, permissions and other attributes, and rejects links, conflicting entries and unsafe paths. Keep the original for backups and executable files. Limits are 4,096 entries and 64 MiB for the input, expanded contents, rebuilt archive and output separately. TAR headers and padding count toward the TAR limit.

SVG input uses intrinsic dimensions or the viewBox. Paths, shapes, groups, transforms, inline styling and linear gradients are supported. Text, embedded images, stylesheet elements, scripts, masks, filters and external references are outside this subset. Unsupported styling and very complex drawings can render incompletely. Inspect the result. ICO uses one embedded PNG up to 256 × 256. TGA reads uncompressed 24-bit RGB and 32-bit RGBA and writes 32-bit RGBA. Farbfeld input rounds 16-bit samples to 8 bits.

## Streaming limits

Fifty routes accept regular input files up to 2 GiB. The converter holds file metadata, packet indexes and codec state in memory. Keep the input unchanged until the CLI returns success. A large output may exceed the input limit of the reverse route.

| Input | Output | Directions |
|---|---|---:|
| WAV, AIFF, AU and FLAC | One another | 12 |
| MP3 | WAV, AIFF, AU or FLAC | 4 |
| WAV, AIFF or AU | MP3, AAC or M4A | 9 |
| AAC and M4A | Each other, WAV, AIFF, AU or FLAC | 10 |
| MP4 or MOV | AAC, M4A, WAV, AIFF, AU or FLAC | 12 |
| MP4 or MOV | MKV | 2 |
| Y4M | MKV | 1 |

AAC encoding from PCM uses two passes. AAC decoding and copying read one packet at a time. AAC-LC is limited to 500,000 packets. Decoded PCM is capped at 2 GiB. Indexed MP4 and MOV files require one media data box and a movie metadata box no larger than 64 MiB. H.264 remuxing accepts up to a million frames with at most 64 MiB per video packet and 1 MiB per audio packet. It validates the video before writing clusters and cues. Streaming Y4M → MKV encodes one FFV1 frame at a time and patches the segment size at completion.

## WebM, Opus and H.265

```sh
convert.sh "screen.webm" --to opus
convert.sh "voice.opus" --to wav
convert.sh "silent.webm" --to ivf
convert.sh "frames.y4m" --to hevc
convert.sh "capture.h265" --to y4m
```

WebM ↔ IVF copies supported silent constant-rate VP8 and VP9 streams. Use Y4M to decode 8-bit 4:2:0 clips with one displayed frame per packet. IVF decoding expects consecutively numbered frames starting at zero. Y4M → IVF or WebM encodes lossy VP8 keyframes at quality 85. Audio-bearing WebM is refused for video-only outputs. WebM → .opus copies Opus packets into Ogg. WebM with Opus or .opus files can be decoded to 48 kHz mono or stereo WAV, AU, AIFF or FLAC, or re-encoded to MP3, AAC or M4A. No new VP9 or Opus bitstream is encoded.

HEVC uses raw Annex B streams (.hevc, .h265 or .265). The decoder requires signaled frame timing and a stable format. The encoder uses progressive 8-bit 4:2:0 Y4M and the ultrafast, zero-latency preset. Encoding is lossy. MP4 and MOV video routes still require H.264. The WebM, IVF, Opus and HEVC paths use in-memory buffers with a 64 MiB input limit.

## MP3, AAC, MP4, MOV and MKV

```sh
convert.sh "interview.mp3" --to wav
convert.sh "lecture.mp4" --to m4a
convert.sh "recording.wav" --to m4a
convert.sh "clip.mp4" --to mkv
convert.sh "camera.mov" --to mp4
convert.sh "interview.mkv" --to m4a
convert.sh "capture.mkv" --to mp4
convert.sh "recording.wav" --to mp3
convert.sh "frames.y4m" --to mp4
```

| Input | Output | Operation |
|---|---|---|
| MP3 | WAV, FLAC, AU, AIFF | Decode MPEG Layer III to 16-bit mono or stereo, honoring supported delay and padding tags |
| AAC, M4A, MP4, MOV, MKV | WAV, FLAC, AU, AIFF | Decode one AAC-LC audio track to 16-bit mono or stereo, omitting video |
| MP3, WAV, FLAC, AU, AIFF | AAC, M4A | Lossy AAC-LC encoding at a target of up to 80 kbit/s per channel. 24-bit PCM is reduced to 16 bits first |
| MP4, MOV, MKV | M4A, AAC | Extract one AAC track without re-encoding. All other tracks are omitted |
| AAC ↔ M4A | Corresponding audio container | Copy AAC packets unchanged |
| WAV, FLAC, AU, AIFF, AAC, M4A, MP4, MOV, MKV | MP3 | Experimental 320 kbit/s MPEG-1 Layer III. Video input uses one AAC track and omits video |
| Y4M or FFV1 MKV | MP4 | Encode H.264 video and retain an optional AAC-LC track from MKV |
| H.264 MKV or MOV | MP4 | Copy video and optional AAC-LC audio |
| MP4, MOV or H.264 MKV | Y4M | Decode silent H.264 in presentation order |
| MP4 or MOV | MKV | Copy H.264 video and optional AAC-LC audio without re-encoding |

The MP3 encoder accepts mono or stereo at 32, 44.1 or 48 kHz. It reduces 24-bit PCM to 16 bits. This first implementation uses long blocks and a fixed bitrate. It passes synthetic tone, noise, channel separation and gapless length checks. Broadband material can have audible distortion. Keep the source and audition the result before use.

Use M4A when trimming matters. Raw AAC uses ADTS framing and cannot preserve gapless edits. Re-encoding MP3 adds another lossy generation. Exporting decoded audio to FLAC preserves the decoded samples. It cannot recover detail lost during earlier compression.

**Streaming MP3.** MP3 → WAV, AIFF, AU or FLAC accepts up to 2 GiB of input and 2 GiB of decoded PCM. A first pass checks packet boundaries and gapless trimming. The second pass decodes in windows. Leading tags and the first frame must fit in 16 MiB. WAV, AIFF and AU → MP3 also stream up to 2 GiB of input. FLAC → MP3 and MP3 → AAC/M4A still require input and decoded PCM within 64 MiB each.

**Video with audio.** Use nonfragmented MP4 or MOV with unrotated H.264 video and at most one AAC-LC audio track for video conversions. For MKV → MP4 the reader accepts H.264 or progressive FFV1 v3 YUV420 with one optional AAC-LC track. H.264 packets are copied. FFV1 is decoded and re-encoded as H.264 one frame at a time. Compressed packets remain in memory. FFV1 transcoding requires constant frame rate, at most 10,000 frames and output up to 64 MiB. See the streaming table for larger MP4 and MOV inputs.

MKV input requires a finite Matroska segment, a default frame duration, millisecond timestamps and unlaced video SimpleBlocks. Audio must start at zero before any declared codec delay. Other codecs, extra tracks, subtitles or unusual edit lists may cause refusal. Use M4A to preserve supported AAC timing gaps. Track copies use millisecond timestamps. Check sync against the presentation timeline, since some readers expose AAC priming samples with negative timestamps. Metadata and chapters are omitted. Y4M cannot carry audio and conversions to Y4M reject movies with sound.

## Lossless media

```sh
convert.sh "recording.aiff" --to flac
convert.sh "master.flac" --to wav
convert.sh "frames.y4m" --to mkv
convert.sh "archive.mkv" --to y4m
```

Conversions between WAV, AIFF, AU and FLAC preserve integer samples, bit depth, channel count and sample rate. Inputs must be mono or stereo with a whole-number rate up to 384 kHz. Supported profiles include classic PCM WAV, common PCM WAVE_FORMAT_EXTENSIBLE layouts, FLAC, uncompressed AIFF and signed linear PCM AU. Tags, cues and other metadata are omitted. There is no resampling, float PCM or AIFF-C support.

All 12 lossless routes stream in bounded blocks. Input files and decoded PCM are limited to **2 GiB each**. The reader checks input size and identity before and after conversion. It accepts up to 65,536 RIFF or IFF chunks. FLAC decoding validates frame order, frame checksums and the complete sample count and audio signature when present. It accepts up to 4,096 metadata blocks within a 16 MiB header and uses a sliding 2 MiB frame search window. Leave the source unchanged and wait for the final success report before using the output.

Y4M carries silent video. The writer encodes lossless FFV1 v3 keyframes with slice checksums. The MKV → Y4M reader also accepts compatible FFV1 v3 streams with inter frames and H.264 video. It rejects extra tracks, so attempting to convert a movie with audio fails before writing. A successful plan only checks the extension pair and file constraints. The codec and timing checks run during conversion.

- Use progressive, square-pixel, 8-bit planar 4:2:0 video with even dimensions of 16–4,096 pixels per axis. Y4M requires explicit `Ip`, `C420jpeg` or `C420`, and plain frame markers. The output assumes square pixels and JPEG chroma placement. Color, aspect and other metadata can be lost. Some readers warn that the FFV1 sample aspect ratio is unspecified.
- Use integer rates from 1 to 120 fps, or multiples of 1000/1001 up to 120000/1001. Each packet timestamp is rounded independently to milliseconds. The Y4M routes require the expected presentation timeline starting at zero. Variable frame rates and live streams are unsupported on these routes.
- Y4M → MKV accepts up to 2 GiB and a million frames. Other Y4M routes limit the raw stream to 64 MiB and 10,000 frames. A compressed clip can exceed the limit when decoded.

## Ebooks

```sh
convert.sh "notes.txt" --to epub
convert.sh "book.epub" --to jsonl
convert.sh "book.epub" --to docx
```

TXT → EPUB creates one reflowable EPUB 3 chapter with one paragraph per line, a navigation document, the title “Converted text”, unspecified language, a content-derived identifier and a fixed build date for reproducible output.

The reader follows the first package in META-INF/container.xml and reads linear XHTML spine items in order. JSON and JSONL give one record per spine item with a one-based `chapter`, the internal `path` and `text`. Markdown retains basic headings. DOCX contains plain paragraphs. Images, styles, scripts and navigation are omitted. Whitespace and layout may change. The reader requires UTF-8 XML and plain relative paths. It rejects encrypted books, external chapter targets, parent traversal and repeated spine paths. EPUB uses the Office ZIP limits below.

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

- This development build was tested on Apple Silicon. Use trusted files. There is no sandbox, signature or notarization for public distribution. Maximum input is 2 GiB on the 50 streaming routes above, 64 MiB on other audio, video, image, archive and PDF routes, and 8 MiB otherwise. Decoded audio on non-streaming MPEG routes and expanded byte streams are capped at 64 MiB. Peak RAM can exceed these limits.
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

The build runs type checking, lint and Blood tests. The independent test harness uses Python 3, the Office libraries in `tests/requirements.txt`, FFmpeg (with libx264, libx265, libvpx, libopus and libmp3lame), FFprobe and zstd for fixtures and reference decoding. It runs the converter with an empty executable search path, compares actual coverage to the CLI registry and tests installation under a temporary prefix. The separate POSIX streaming suite needs about 2 GiB of temporary storage. It compares a six-minute variable-bitrate MP3 with independent decoding, checks AAC trimming and packet copies, compares large video frames and packet hashes, verifies sample hashes across large conversions and tests cleanup after a write failure. The archive includes the [upstream notices](notices/).

The project uses the [MIT license](LICENSE). See the [Bloodmpeg source notes](vendor/README.md) for third-party code, version pins and local adaptations.
