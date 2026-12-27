# convert.sh

A local file converter for AI agents, written in Blood. Convert trusted files offline with a single executable. No accounts, API keys, external conversion commands or server.

```sh
convert.sh formats --core --from csv
convert.sh plan "sales.csv" --to json
convert.sh "sales.csv" --to json
```

**0.1.0-alpha.19** focuses on 30 core directions. The other 1,034 directions are experimental and remain available through `convert.sh formats`. The complete catalog covers 93 canonical labels, including byte encodings. A direction counts one input and one output. Successful examples do not guarantee support for every document, codec or layout.

## Try it without installing

Use a trusted distribution for your operating system and CPU. Builds target Apple Silicon and Ubuntu 24.04 ARM64 or x86-64 v3. The Linux x86-64 suite runs under emulation. The macOS build lacks distribution signing and notarization. Use trusted inputs only. The program has no sandbox.

Extract the ZIP, open a terminal in the extracted folder and run the bundled demo. It prints a fresh temporary directory with generated files and checks the text and leading zeroes after conversion.

```sh
./dist/convert.sh doctor
./scripts/demo.sh
```

## Install for an agent

For the private pilot, keep the trusted standalone installer and matching ZIP in the same directory. Run this command from that directory. Choose the agent flags you need or omit both for just the CLI.

```sh
sh convert-sh-0.1.0-alpha.19-install.sh --codex --claude
```

The installer selects your platform and verifies the archive against an embedded SHA-256 before extraction. It needs `unzip` and either `shasum` or `sha256sum`. Set `CONVERT_SH_ARCHIVE_DIR` to an absolute directory for strictly offline installation. Without a local ZIP it tries the matching versioned GitHub release using curl. The remote path requires published release assets. There is no live public installer URL for this private pilot.

From a trusted extracted distribution or a local build, use `./install.sh` with the same options. The installer does not edit your shell configuration. It puts the executable in `~/.local/bin/convert.sh` unless you set an absolute `PREFIX`. If the directory is absent from PATH, use the absolute path.

| Option | Skill location |
|---|---|
| `--codex` | `~/.agents/skills/convert-sh` or `$CODEX_HOME/skills/convert-sh` when set |
| `--claude` | `~/.claude/skills/convert-sh` or `$CLAUDE_CONFIG_DIR/skills/convert-sh` when set |
| `--skill-dir /absolute/skills` | The `convert-sh` folder under the specified skill root |

Open a fresh agent session. In Codex mention `$convert-sh`. In Claude Code use `/convert-sh`. Try “Convert sales.csv to JSON in the same directory and verify that the row count and identifiers are intact.” Other shell-capable agents can read [the instructions](skills/convert-sh/SKILL.md) and invoke the binary directly. See [Codex skills](https://developers.openai.com/codex/skills/) and [Claude Code skills](https://code.claude.com/docs/en/skills) for agent-specific discovery.

**Update or remove.** Existing files and skills are left untouched. For upgrades, move your old binary and installed skill directories aside before running the installer. Alpha.18 used `~/.codex/skills/convert-sh` by default. Verify `convert.sh doctor` and the demo with the new binary before removing backups. To uninstall, remove only the installed skill directories and binary. Preserve any local edits.

## The 30 core directions

| Workflow | Count | Directions and limits |
|---|---:|---|
| Images | 8 | JPG ↔ PNG, JPG ↔ WebP, PNG ↔ WebP, JPG or PNG → PDF. JPEG needs opaque pixels. Image PDFs contain one page. |
| Text extraction | 6 | PDF, DOCX or PPTX → Markdown or TXT. Readable text only. Check layout and order. No OCR. |
| Document generation | 4 | Markdown → PDF, DOCX or HTML. HTML → Markdown. Basic styles and limited PDF glyphs. |
| Tables | 6 | CSV ↔ XLSX, CSV ↔ JSON, JSON ↔ JSONL. Use rectangular records, unique headings and one selected sheet. |
| Media | 6 | MOV → MP4, MP4 → MP3, GIF or JPG, WAV or M4A → MP3. Check supported codecs. GIF drops audio. |

`convert.sh doctor` reports `core_pairs`. `formats --core` returns the launch subset. Add `--from EXT` for a single source. A recognized format with no core destinations returns zero pairs in that filtered view. Omit `--core` for the full catalog. Successful conversions and plans label each direction as `core` or `experimental` in the JSON `tier` field. Error reports leave that field empty.

**Before reporting an issue**, record the version, operating system, input and output extensions, exit code and the JSON status and note. Check for sensitive paths and data before sharing. Include a small non-sensitive reproduction if possible. Never upload private originals.

## Agent interface

- `doctor` reports the version and coverage of this build. `formats` returns canonical inputs and targets. An empty target list indicates an output-only format. `formats --from jpg` resolves aliases.
- `plan INPUT OUTPUT` checks the extension pair, input type and size, and destination availability. It never decodes or writes the file. It does not check free space or promise a successful conversion.
- `INPUT OUTPUT` writes a new file. `INPUT --to EXT` replaces the final extension in the destination name. Recognized compound TAR suffixes are replaced as a unit. Paths are case-sensitive on systems that support it. Format labels are case-insensitive.
- JSON is the default for all operational commands. A trailing `--json` is accepted. `--help` and `--version` return text.
- A conversion returns `status`, `engine`, `output`, `bytes`, `tier` and `note`. Read the note before accepting lossy output. For multiple inputs, use `convert.sh plan batch a.docx b.odt --to pdf`, then `convert.sh batch a.docx b.odt --to pdf`. Duplicate destination strings stop the batch before writing. Otherwise results are JSON Lines in input order. The CLI continues after individual failures and exits with the first nonzero code. Successful files remain in place.

| Exit | Meaning |
|---:|---|
| 0 | Success, plan or discovery |
| 2 | Invalid usage, format or conversion pair |
| 3 | Filesystem error, non-regular input or size limit |
| 4 | Destination already exists |
| 5 | Unsupported contents, malformed input, codec limits or a frame, page or sheet outside the file |
| 6 | No usable text in a document or ebook |

## Native coverage

| Area | Directions | What to expect |
|---|---:|---|
| Images | 217 | PNG, JPEG, WebP, BMP, QOI, GIF, PPM, PGM, PBM, PAM, TGA, ICO, TIFF and farbfeld (.ff) to each other. SVG and APNG to all 14 outputs. GIF and WebP to APNG. GIF, WebP, PNG, APNG and TIFF to ZIP |
| 3D scenes and meshes | 32 | OBJ, STL, OFF, PLY, GLB and glTF to one another. GLB or glTF to textured OBJ in ZIP |
| Archives | 46 | ZIP, TAR, TGZ and TZST to one another, plus TXZ input. All five export JSON, JSONL, CSV, TSV, XLSX and ODS inventories |
| Raw bytes | 49 | BIN, Base64, hex, gzip, zlib, raw DEFLATE and Zstandard to one another, plus XZ input |
| Tables | 16 | CSV ↔ TSV. Either to JSON, JSONL, Markdown or HTML. JSON and JSONL to CSV, TSV or XLSX |
| JSON | 2 | JSON arrays ↔ JSON Lines |
| Audio | 12 | WAV, FLAC, AIFF and AU to each other, signed 16-bit or 24-bit PCM |
| Video | 10 | Y4M ↔ MKV, MP4, M1V or M2V. MOV → Y4M. MKV → MP4 with optional AAC |
| Animation to video | 24 | GIF, WebP or APNG → Y4M, MKV, MP4, WebM, IVF, HEVC, M1V or M2V |
| MPEG streams | 19 | MPG → M1V, M2V or MP2. TS ↔ MP4, AAC, M4A, MP2, AC3 or EAC3. MOV → TS. TS → H264, HEVC or M2V |
| Video frames | 54 | MP4, MOV, MKV, Y4M, HEVC, IVF, WebM, M1V and M2V to PNG, JPEG, animated WebP, GIF, APNG or ZIP |
| Compressed audio | 57 | MP3 and AAC decoding and encoding, MP4/MOV/MKV audio extraction, AAC ↔ M4A, MP3 or AAC-LC tracks to Opus |
| Broadcast audio | 48 | MP1, MP2, AC3 and EAC3 input. MP2 and AC3 output. See [supported audio paths](#broadcast-audio) |
| Video container | 3 | MP4 or MOV → MKV, MOV → MP4 with H.264 or HEVC and optional AAC-LC |
| WebM, IVF and Opus | 29 | WebM, IVF and Y4M interchange, WebM ↔ MKV, WebM or IVF → MP4, Opus extraction, encoding and audio conversion |
| HEVC | 6 | Raw H.265 Annex B ↔ Y4M or MP4, MOV or MKV → raw HEVC |
| Ebooks | 15 | TXT or Markdown → EPUB. TXT → FB2. EPUB ↔ FB2. Both to TXT, Markdown, HTML and DOCX. EPUB to JSON or JSONL |
| Captions | 12 | SRT ↔ WebVTT, both to TXT, both to and from timed JSON or JSONL |
| Word and PowerPoint | 11 | DOCX and PPTX → TXT, HTML, Markdown or ODT. TXT or PPTX → DOCX. TXT → ODT |
| OpenDocument | 8 | ODT and ODP to TXT, Markdown, DOCX or HTML |
| Workbooks | 18 | XLSX ↔ ODS. Both to CSV, TSV, JSON, JSONL or HTML. CSV and TSV to either workbook. JSON and JSONL to ODS |
| PDF | 5 | PDF → TXT, Markdown, HTML, JSON or JSONL |
| AVIF and HEIC | 62 | Both exchange with the 14 raster formats and each other. SVG or APNG to either. PDF outputs counted below |
| QuickTime and WebM output | 16 | MP4 and MOV to WebM. MP4, MKV, Y4M, HEVC, WebM, IVF, AAC, M4A, TS, APNG, GIF, WebP, M1V and M2V to MOV |
| AVI, FLV, ASF and program streams | 27 | 8 AVI routes, 11 FLV routes, 3 WMV extractions or remuxes and 5 MPG writers |
| Vorbis and Apple Lossless | 34 | Ogg Vorbis and ALAC to one another and to or from WAV, AIFF, AU, FLAC, MP3, AAC, Opus or M4A |
| PDF publishing and preview | 55 | 18 image inputs and 16 text, ebook, Office or table inputs to PDF. PDF to 14 raster formats, DOCX, ODT, PPTX, ODP, RTF, EPUB or FB2 |
| Editable slides | 14 | TXT, Markdown, HTML, RTF, DOCX or ODT to PPTX or ODP. PPTX ↔ ODP |
| Older Office files | 31 | DOC and PPT to 11 text, document, slide and ebook targets each. XLS to 9 table, workbook and publishing targets |
| Rich text and ebooks | 53 | HTML, RTF, Markdown, text, Office and ebook interchange including unencrypted MOBI and AZW3 input |
| Structured data | 14 | YAML to JSON, JSONL, CSV, TSV, XLSX or ODS. JSON, JSONL, CSV, TSV, TOML or XML to YAML. XML to JSON or TXT |
| Legacy workbook output | 4 | CSV, TSV, XLSX or ODS to XLS |
| Flat OpenDocument text | 17 | DOC, PPT, DOCX, ODT, EPUB, FB2, PDF, TXT, HTML or RTF to XML. Flat text XML to DOCX, ODT, HTML, EPUB, FB2, RTF or PDF |
| Pandoc JSON | 14 | DOCX, FB2, HTML, RTF or Markdown to document JSON. Document JSON to those five, EPUB, ODT, PDF or PPTX |
| Table publishing | 12 | CSV or TSV to DOCX, EPUB, FB2, ODT, PPTX or RTF |
| Ebook slides | 2 | EPUB or FB2 to PPTX |
| MOBI 6 output | 14 | TXT, Markdown, HTML, RTF, AZW3, EPUB, FB2, DOC, PPT, DOCX, PPTX, ODT, ODP or PDF to MOBI |
| Markup and configuration | 2 | Markdown → HTML fragment, TOML → JSON |

Aliases include fodt for flat text documents, asf and wma for the WMV container reader, oga, yml, azw, xhtml, heif, aif, snd, jpg, tif, b64, markdown, htm, ndjson, gzip, zstd, webvtt, farbfeld, ec3, h265, 265, avc, mts, m2ts, mpeg and vob. Use bin for unstructured bytes. There is no automatic file upload or fallback installation.

## Publishing, books and structured data

**PDF and slides.** Use `convert.sh report.docx report.pdf` for reflowed text or `convert.sh deck.ppt deck.pptx` for editable slide text. Use `--sheet N` to publish one sheet. HTML, RTF and Markdown can preserve some heading sizes and emphasis in PDF. The text writer supports printable WinAnsi and limited Greek and Russian through embedded bitmap glyphs. Unsupported characters such as CJK cause an error. Original pagination, graphics, themes and complex layout can be lost. Image inputs produce a single RGB page over white.

**PDF input.** Use `convert.sh file.pdf page.png --page 2` to preview basic text or a single scaled and translated RGB image. The image must be unmasked, 8-bit and raw, JPEG or Flate. Complex pages, vector graphics and many fonts are outside the preview subset. Reflow to DOCX, ODT, slides, EPUB, FB2 or RTF uses extractable text in stream order. Scans require OCR elsewhere.

**Legacy Office.** Unencrypted Office 97–2003 compound files support Word main text, active PowerPoint slide text and Excel BIFF8 cells. Macros are never executed. XLS exports cached formula results and raw date serials as text. Use JSON, HTML or PDF to include all sheets, including hidden ones. Select a single sheet with `--sheet N` for other multi-sheet exports. DOC and PPT can write TXT, Markdown, DOCX, ODT, HTML, RTF, EPUB, FB2, PDF, PPTX, ODP, MOBI and flat OpenDocument text. For XLS output use CSV, TSV or one XLSX or ODS sheet. The BIFF8 writer stores literal strings on one worksheet, up to 65,536 rows, 256 columns, 500,000 cells, 32,767 UTF-16 units per cell and 8 MiB overall.

**Books and markup.** Use `convert.sh chapter.html chapter.md` or `convert.sh book.azw3 book.epub`. Basic headings and emphasis survive where supported. HTML, RTF and Kindle imports can lose images, links, fields and advanced styling. MOBI and KF8 import handles raw or PalmDOC-compressed text, including supported dual-format files. Encrypted and HUFF/CDIC books are unsupported. AZW3 is input only. Use `convert.sh notes.md notes.mobi` for a standalone MOBI 6 with uncompressed UTF-8 HTML, basic headings and emphasis, up to 8 MiB. Artwork and external resources are omitted.

**Document interchange.** Try `convert.sh draft.md draft.json` and `convert.sh draft.json draft.docx`. Document routes use Pandoc JSON 1.23 with paragraphs, headings, code and common inline styles. Unsupported nodes such as tables can fail. Links and image references become text and metadata is discarded. A JSON array of records still uses the separate table routes. CSV and TSV publishing renders each row as tab-separated paragraph text.

**Flat documents.** Document exports to .xml or .fodt write Flat OpenDocument Text. The reverse document routes require a flat text document with an explicit OpenDocument text MIME type. For arbitrary XML choose TXT, JSON or YAML.

**Data.** YAML requires one document with unique string keys. Aliases and explicit tags are refused. Use arrays of rectangular scalar records for tables. XML produces an ordered tree with qualified names, attributes and mixed text, or concatenated text for TXT. Comments are omitted. DTDs are rejected.

**AVIF and HEIC.** Use single AV1 or HEVC pictures without a grid or auxiliary images. Output uses lossy 4:2:0 over white at even dimensions from 16×16 to 4096×2304. AVIF encoding requires multiples of eight. Many phone originals use grids.

## Tables, transcripts and archive listings

```sh
convert.sh "records.jsonl" --to xlsx
convert.sh "captions.vtt" --to jsonl
convert.sh "backup.tar.xz" --to json
convert.sh "payload.xz" --to bin
```

JSON arrays and JSONL export to tables when every record has the same unique, nonblank keys. The first record sets column order. Values must be scalars. Numbers retain their spelling, booleans become text and null becomes an empty cell. Nested data and mismatched columns fail. XLSX and ODS store literal strings. CSV and TSV also export to HTML and Markdown as rectangular tables with first-row headings, escaped markup and explicit line breaks. Check CSV and TSV for formula-like content before opening them in spreadsheet software.

SRT and VTT → TXT drops timestamps. JSON and JSONL retain `cue`, `start_ms`, `end_ms` and multiline `text` in input order. Cue numbers start at 1. Use full timestamps without layout settings. To rebuild SRT or VTT, supply JSON or JSONL with those fields. Times must be integer milliseconds below 360,000,000 with end after start. Omit cue numbers or number consecutively from 1. Blank lines, timing arrows inside text and extra fields are refused.

Archive → JSON returns an array of normalized `path`, `bytes` and `directory` fields. JSONL emits one object per entry. CSV and TSV use the same column names. For a spreadsheet, use `convert.sh bundle.tar.gz listing.xlsx` or choose ODS. Both generate literal text cells even when a member name begins with a formula character. Keep the workbook under 8 MiB. Treat file names as untrusted text in spreadsheets. The reader validates and decompresses the archive in memory. The same limits apply as when repacking. Use .xz for a single compressed stream and .tar.xz for an archive.

## Archives and graphics

```sh
convert.sh "logs.zip" --to tar.gz
convert.sh "backup.tar.xz" --to zip
convert.sh "mark.svg" --to png
convert.sh "icon.png" --to ico
convert.sh "photo.jpg" --to tiff
convert.sh "scan.tif" "page-two.png" --page 2
convert.sh "scan.tif" "pages.zip"
convert.sh "animation.webp" "poster.png" --frame 3
convert.sh plan "animation.gif" "third.png" --frame 3
convert.sh "animation.gif" "third.png" --frame 3
convert.sh "animation.gif" "frames.zip"
convert.sh "animation.gif" "animation.webp"
convert.sh "animation.gif" "still.webp" --frame 2
convert.sh "motion.png" "fourth.png" --frame 4
convert.sh "motion.apng" --to zip
convert.sh "depth.pgm" --to png
convert.sh "mask.pbm" --to tiff
convert.sh "rgba.pam" --to png
convert.sh "animation.gif" --to apng
convert.sh "loop.webp" --to apng
convert.sh "motion.apng" --to webp
convert.sh "panel.obj" --to stl
```

**3D scenes.** Use `convert.sh scene.gltf scene.glb` to pack a self-contained glTF 2.0 scene. The reverse route embeds data in the JSON. Scene packing preserves material, skin and animation definitions and aligns merged buffers. Supply up to 256 embedded buffers and 512 PNG or JPEG images. External paths and URLs are refused.

For a textured OBJ, use `convert.sh scene.glb bundle.zip` or provide a .gltf input. The ZIP includes `model.obj`, `model.mtl` and referenced images with generated names. It supports UV0, base color, emissive and normal maps, opacity, roughness and metallic factors. Secondary UV sets and texture transforms are unsupported. Check the material appearance in the destination viewer.

**3D meshes.** Convert static meshes among OBJ, OFF, STL, PLY, glTF and GLB. STL accepts single-solid ASCII or binary and writes binary. PLY reads ASCII or either binary byte order and writes little-endian binary. Triangles and planar convex quads are supported. Check scale and winding before printing. Limits are 8 MiB input, 64 MiB output, 600,000 vertices and 200,000 triangles.

GLB 2.0 input reads a default static scene with one embedded buffer. Triangle lists, strips and fans, indexed or unindexed positions and hierarchical matrix or translation, rotation and scale transforms are supported. Mirrored transforms reverse winding. GLB → OBJ can carry UVs, normals and RGB, and GLB → PLY can carry normals and RGBA. Base colors can be baked into vertex colors. PLY and OBJ vertex colors can be retained in indexed GLB output. Plain mesh exports omit texture files. Linked resources, animation, skinning, morph targets, sparse accessors and compressed geometry are outside this static subset. Limit scenes to 8,192 nodes and 1.2 million indices.

Archive conversions rebuild regular files and directories in memory. No member is extracted to disk. ZIP input accepts a single empty root directory and DOS or POSIX directory markers without a trailing slash. Use ZIP (stored or deflated), TAR, TGZ (.tar.gz) or TZST (.tar.zst). TXZ (.tar.xz) is input only. Use plain .gz and .zst for single byte streams. The converter normalizes paths, drops timestamps, permissions and other attributes, and rejects links, conflicting entries and unsafe paths. Keep the original for backups and executable files. Limits are 4,096 entries and 64 MiB for the input, expanded contents, rebuilt archive and output separately. TAR headers and padding count toward the TAR limit.

SVG input uses intrinsic dimensions or the viewBox. Paths, shapes, groups, transforms, inline styling and linear gradients are supported. Embedded CSS accepts simple tag, class and ID selectors, up to 128 rules. A built-in display font supports ASCII, precomposed Latin accents, Greek and Russian letters, selected punctuation, inherited bold and italic, spacing, positioning and anchors. Use numeric or px sizes. Simple styled `tspan` children support x/y/dx/dy positioning. Common combining pairs and unpointed Hebrew with decimal runs and direction handling are supported. Limit text to 4,096 bytes per element and 16,384 in total. Custom fonts, nested spans, full bidirectional layout, complex shaping, embedded images, scripts, masks, filters and external references are unsupported. Unsupported styling and very complex drawings can render incompletely. Inspect the result. ICO uses one embedded PNG up to 256 × 256. TGA reads uncompressed 24-bit RGB and 32-bit RGBA and writes 32-bit RGBA. Farbfeld input rounds 16-bit samples to 8 bits.

**Netpbm.** Read one grayscale PGM (P2 or P5) or monochrome PBM (P1 or P4) per file. Plain formats accept whitespace and comments. Packed PBM reads the most significant bit first and ignores padding at the end of each row. PGM accepts maximum sample values from 1 through 65,535. Binary samples above 8 bits use big-endian byte order. All gray levels are scaled to 8 bits. Keep the original for higher-precision measurements. The writers emit binary P4 and P5.

**PAM.** Read a single P7 image with monochrome, gray or RGB tuples and optional alpha. If TUPLTYPE is absent, depths 1 through 4 imply gray, gray with alpha, RGB and RGBA respectively. The header limit is 64 KiB. Samples with maxima up to 65,535 are rounded to 8 bits. PAM output always uses straight RGBA8 and is limited to 64 MiB.

**Animated WebP output.** GIF → WebP preserves multiple frames by default. Each frame uses lossless VP8L. The encoder writes changed rectangles, retaining transparency, delays and total playback count. GIF counts repeats after the first play, while [WebP counts plays](https://developers.google.com/speed/webp/docs/riff_container). Two GIF repeats therefore become three WebP plays. No GIF loop extension means one play and zero means infinite. The encoder refuses 65,535 finite repeats because the total would exceed the WebP field. A single frame produces a still. Use `--frame N` to export just one frame. Limit the output to 64 MiB.

**Animated PNG.** Use .apng for explicit animation input, or .png for either animated or still files. Select a frame from a .png into a different .png path with `--frame N`. When the default PNG is a separate fallback image, frame 1 starts at the first animation frame. The [APNG timing fields](https://www.w3.org/TR/png-3/#acTL-chunk) are exported in the ZIP manifest as `delay_num` and `delay_den` in seconds, with a zero denominator normalized to 100. `delay_ms` is rounded to the nearest millisecond. Still outputs use 8-bit channels. GIF → APNG and WebP → APNG preserve animation by default. Durations must fit a reduced 16-bit fraction of a second. With `--frame N` the output is a single-frame APNG played once.

Use the .apng suffix to preserve animation on conversion to WebP. The .png → WebP route still extracts one frame. APNG → WebP rounds cumulative frame boundaries to milliseconds so fractional delays do not accumulate whole milliseconds of drift per frame. Inputs over 65,535 plays or 16,777,215 ms per frame are refused. These animation writers use up to 4,095 frames and 64 MiB of output. Use .apng or .webp as the input to preserve animation in GIF output.

**Animated GIF output.** GIF uses exact colors where representable. For larger palettes, the encoder clusters each frame into at most 256 colors. An alpha below 128 becomes transparent, other pixels become opaque and hidden RGB can change. A later transparent frame can require reducing the first frame to 255 opaque colors. Cumulative times round to 10 ms. Delays above 655,350 ms and finite play counts above 65,536 are refused. Use `--frame N` to export one still. Choose APNG or WebP when gradients or partial transparency matter.

**Frame extraction.** Select a still with `--frame N` after the output or `--to EXT`. Counting starts at 1 and defaults to the first frame. The decoder applies preceding frames, transparency and disposal before exporting the full canvas. GIF, WebP, PNG or APNG → ZIP exports every composited frame as `frame-0001.png`, etc. The ordered `frames` array in `manifest.json` contains the file names and `delay_ms` values. The manifest also records canvas dimensions and the source loop count (zero means forever, null means unspecified). Export is limited to 4,095 frames, 268,435,456 cumulative canvas pixels and 64 MiB for the PNGs and final ZIP separately. The WebP decoder starts with a transparent canvas and clears disposed rectangles to transparent black. Static PNG and WebP yield one untimed frame. Still conversions omit timing and animation.

**Frame and page selection.** Planning checks the option and range of 1–4,095 without decoding. The conversion checks whether the requested item exists. If it is missing, exit code 5 and `selection_out_of_range` report the available range. Omit the selector for ZIP exports.

**TIFF output and JPEG orientation.** TIFF output is a single classic little-endian image with Deflate-compressed strips and 8-bit RGB or straight RGBA samples. The file is limited to 64 MiB. JPEG input applies all eight EXIF orientation values, including reflections, before conversion. Metadata and color profiles are dropped.

**TIFF input.** Use .tif or .tiff for classic strip-based images. Choose a page with `--page N` after the destination, starting at 1. The default is the first page. TIFF → ZIP exports the top-level pages in order as `page-0001.png`, etc. The `pages` array in `manifest.json` records each file name, width and height after orientation. The frame export limits above also apply to pages. Subdirectories and embedded thumbnails are skipped. Supported compression includes uncompressed, LZW, PackBits and zlib Deflate. Use interleaved unsigned 8-bit or 16-bit grayscale or RGB with optional alpha, or palette and low-bit grayscale images. Both byte orders, horizontal prediction and all eight orientations are supported. Output uses 8-bit channels. The reader limits each decoded strip to 64 MiB and the image to 65,536 strips. BigTIFF, tiles, JPEG or fax compression, CMYK and YCbCr are unsupported.

## Video frames for agents

```sh
convert.sh "clip.mp4" "preview.png" --frame 12
convert.sh "clip.mov" --to webp
convert.sh "recording.mkv" --to zip
convert.sh "sequence.y4m" --to apng
convert.sh "demo.m2v" --to gif
```

PNG and JPEG default to display frame 1. WebP and APNG preserve the sequence for one play, rounding cumulative times to milliseconds. GIF exports one play with centisecond timing. Use `--frame N` for a single PNG, JPEG, GIF or WebP. ZIP contains ordered PNGs and `manifest.json` with width, height, `fps_num`, `fps_den` and per-frame `file` and `delay_ms`. Frame export omits audio.

Use progressive YUV420 up to 4,096 pixels per side. MP4 and MOV accept H.264 or HEVC. MKV also accepts FFV1. The converter applies presentation order and supported camera rotations. Container HEVC accepts limited-range 8- or 10-bit video and reduces 10-bit samples to 8 bits. Color conversion assumes limited-range BT.601 with one chroma sample per 2×2 block. Check colors against the source.

MP4, MOV, MKV and Y4M accept up to 2 GiB. Select up to frame 1,000,000. Y4M seeks directly. Compressed input decodes through the requested frame, so a successful still does not validate the rest of a clip. H.264 sequences allow 128 MiB of pending reordered frames. All sequence exports have limits of 4,095 frames, 268,435,456 total pixels and 64 MiB encoded output.

Other inputs retain 64 MiB limits on input and decoded Y4M. Use VP8/VP9/AV1 in WebM or IVF, timed raw HEVC, or elementary MPEG-1 (.m1v) and MPEG-2 (.m2v) video. M1V and M2V convert both ways with Y4M. These routes assume square pixels and exclude repeated fields and interlaced pictures. Encoding is lossy and requires an MPEG-compatible frame rate.

## Animation to video

```sh
convert.sh demo.gif demo.mp4
convert.sh animation.apng silent.webm
convert.sh clip.webp frames.y4m
```

One play becomes silent, progressive 8-bit 4:2:0 video. The converter composites transparency over white, repeats pictures to represent each delay and tries exact timing first. It accepts a constant clock up to 120 fps with at most half a millisecond of rounding per boundary. Zero delays and timings that cannot fit the selected codec are refused. Use even dimensions from 16 to 4096 and up to 4,095 source frames or 10,000 expanded frames. Input, intermediate Y4M and output must each fit 64 MiB. There is no loop metadata. MKV uses FFV1, MP4 uses H.264 and WebM and IVF use VP8. Use .hevc, .m1v or .m2v for elementary video.

## QuickTime, variable frame rates and legacy video

- MP4 or MKV → MOV writes a QuickTime index ahead of the media. Use compatible H.264 or HEVC and optional AAC for stream copying. Other MOV paths may encode video or discard audio. Review the plan.
- MP4 or MOV → WebM encodes VP8 and can transcode a synchronized 44.1 or 48 kHz AAC track to Opus. Limit exports to 4,095 frames and 64 MiB output.
- MP4 and MOV support variable presentation intervals for WebM, animation and frame exports. Timestamps must be distinct at millisecond precision. ZIP manifests use `fps_num: 0` and per-frame delays for irregular timing. The last delay uses the nominal sample duration. GIF rounds to 10 ms. Use constant-rate input for Y4M.
- Classic AVI accepts I420, YV12, MJPEG or supported AVC for applicable video paths. AVI can extract matching PCM, MP3 or H.264. Video output is silent. AVC stream copy requires no B-frames. Y4M, MOV and MP4 can write AVI.
- Classic FLV supports H.264 with optional AAC or audio-only paths, including MP3. MP4, MOV, Y4M, AAC, M4A and MP3 can write FLV. Fixed-packet ASF (.wmv, .asf, .wma) can copy supported compressed streams to MKV or extract existing MP3 or PCM tracks. WMV and WMA codecs have no native decoder or encoder here.

## MPEG transport and program streams

```sh
convert.sh camera.m2ts clip.mp4
convert.sh clip.mp4 broadcast.ts
convert.sh broadcast.ts audio.m4a
convert.sh archive.vob video.m2v
```

TS reads 188-byte packets and M2TS reads 192-byte packets. Supply one program with at most one supported video and one supported audio track. Use H.264 with a keyframe first, one timestamped picture per PES, at least two pictures, constant frame rate and optional contiguous AAC-LC for MP4 output. For elementary extraction choose the matching codec. A stream copy checks framing and metadata without fully decoding the bitstream. Other tracks and timestamps are dropped during elementary extraction.

MP4 and MOV to TS copy H.264 or HEVC with optional AAC-LC. Rotated video is refused. Audio-only TS supports AAC-LC, Layer II, AC-3 or E-AC-3. Gapless trim and edit metadata cannot be carried through TS. Plain MPEG program streams (.mpg, .mpeg or .vob) can export a matching MPEG-1 or MPEG-2 video track or Layer II audio. For MPG with audio, supply a single-program TS or M2TS with timed MPEG-2 video and MP2 audio. This copies both tracks with their relative timestamps. For a single-track MPG, supply M1V, M2V or MP2, or encode Y4M to MPEG-2. No DVD navigation or decryption. Use inputs and outputs up to 64 MiB.

## Streaming limits

103 routes accept regular input files up to 2 GiB. The converter holds file metadata, packet indexes and codec state in memory. Keep the input unchanged until the CLI returns success. A large output may exceed the input limit of the reverse route.

| Input | Output | Directions |
|---|---|---:|
| WAV, AIFF, AU and FLAC | One another | 12 |
| MP3 | WAV, AIFF, AU or FLAC | 4 |
| WAV, AIFF or AU | MP3, AAC, M4A, MP2 or AC3 | 15 |
| AAC and M4A | Each other, WAV, AIFF, AU, FLAC or MP3 | 12 |
| MP4, MOV or MKV | AAC, M4A, WAV, AIFF, AU, FLAC or MP3 | 21 |
| MOV | MP4 | 1 |
| MP4 or MKV | MOV | 2 |
| MP4 or MOV | WebM | 2 |
| MP4 or MOV | MKV, Y4M or HEVC | 6 |
| MKV | Y4M, MP4 or HEVC | 3 |
| Y4M | MKV | 1 |
| MP4, MOV, MKV or Y4M | PNG, JPEG, WebP, APNG, GIF or ZIP | 24 |

Ogg means Vorbis here. Use .opus for Opus. The .alac extension selects Apple Lossless in an M4A container. Mono and stereo PCM16 and PCM24 are supported. Vorbis encoding is lossy and decoding yields PCM16. M4A with ALAC can also export directly to WAV, AIFF, AU, FLAC, MP3, AAC or Opus. These ALAC and Vorbis paths have 64 MiB limits. The streaming table assumes AAC-LC for M4A.

AAC encoding from PCM uses two passes. AAC decoding and copying read one packet at a time. AAC-LC is limited to 500,000 packets. Decoded PCM is capped at 2 GiB. Indexed MP4 and MOV files require one media data box and a movie metadata box no larger than 64 MiB. H.264 and HEVC remuxing accepts up to a million frames with at most 64 MiB per video packet and 1 MiB per audio packet. It validates the video before writing clusters and cues. Streaming Y4M → MKV encodes one FFV1 frame at a time and patches the segment size at completion.

## Broadcast audio

```sh
convert.sh "track.eac3" --to wav
convert.sh "interview.mp2" --to flac
convert.sh "mix.aiff" --to ac3
```

Use raw MPEG Layer I (.mp1), Layer II (.mp2), AC-3 (.ac3) and E-AC-3 (.eac3 or .ec3) audio. Each accepts a single mono or stereo stream and exports 16-bit WAV, AIFF, AU or FLAC, or lossy MP3, AAC, M4A, Opus, MP2 or AC3 where the destination differs. Use contiguous complete packets without tags. Dependent programs and gapless metadata are unsupported.

For surround, AC-3 and E-AC-3 also decode to 16-bit extensible WAV with a stable speaker layout. WAV → AC-3 accepts supported 3–6 channel 16-bit or 24-bit PCM with an explicit WAVEFORMATEXTENSIBLE speaker mask. Rear left and right become side left and right in AC-3. Other conversions in this section require mono or stereo.

WAV, AIFF, AU, FLAC and MP3 can also encode to MP2 or AC3. Use signed 16- or 24-bit PCM. Encoding keeps 16 bits. MP2 accepts 16, 22.05, 24, 32, 44.1 or 48 kHz. AC3 accepts 32, 44.1 or 48 kHz. MP2 adds 481 samples of filter delay, AC3 adds 256, and both pad the final frame. WAV, AIFF and AU encode in blocks up to 2 GiB input. Other paths in this section allow 64 MiB each of input and decoded PCM.

## Choosing a video or audio codec

```sh
convert.sh "screen.webm" --to opus
convert.sh "voice.opus" --to wav
convert.sh "silent.webm" --to ivf
convert.sh "frames.y4m" "lossless.webm" --codec vp9
convert.sh plan "frames.y4m" "lossless.ivf" --codec av1
convert.sh "frames.y4m" "lossless.ivf" --codec av1
convert.sh "frames.y4m" "movie.mp4" --codec hevc
convert.sh "screen.webm" "with-audio.mp4"
convert.sh "screen.webm" "copied.mkv"
convert.sh "stereo48.wav" --to opus
convert.sh "frames.y4m" --to hevc
convert.sh "capture.h265" --to y4m
```

**WebM and IVF.** For silent constant-rate VP8, VP9 or AV1, copy WebM ↔ IVF or decode to Y4M. Allow one displayed picture per packet. VP8 and VP9 IVF decoding expects consecutive timestamps from zero. These routes use a 64 MiB input limit and a 64 MiB decoded video limit. WebM with audio is refused for IVF and Y4M outputs. Frame exports ignore audio.

**Lossless video.** Y4M → IVF or WebM defaults to lossy VP8 keyframes at quality 85. Append `--codec vp9` or `--codec av1` for experimental lossless encoding. Both preserve the input YUV samples. After a keyframe, the encoder predicts from the same position in the previous frame and skips unchanged blocks. It inserts a keyframe every 60 frames and can choose one sooner on a scene change. There is no motion search, so moving or noisy footage can produce large files. Use progressive 8-bit YUV420 with both dimensions divisible by eight. VP9 profile 0 supports up to 4096 × 4096 and AV1 Main up to 4096 × 2304. These choices also work with `plan` and `--to`.

**Keeping sound.** WebM ↔ MKV copies VP8, VP9 or AV1 and an optional synchronized Opus track. WebM → MP4 encodes H.264 from 8-bit YUV420 and converts Opus to AAC-LC. Both encodes are lossy. IVF → MP4 is silent. Extra tracks, audio gaps and incompatible start times can cause refusal. Check synchronization after conversion. Metadata is omitted.

**Opus.** MP3, ADTS AAC and AAC-LC audio in M4A, MP4, MOV or MKV can be transcoded to Opus. This is lossy and omits video. Use 44.1 or 48 kHz mono or stereo. WebM → .opus copies Opus packets into Ogg. Decode WebM with Opus or .opus to 48 kHz mono or stereo WAV, AU, AIFF or FLAC, or re-encode to MP3, AAC or M4A. WAV, AIFF, AU and FLAC → .opus uses an experimental, lossy, fullband CELT encoder with 2.5 ms packets at about 259 kbit/s for mono or 515 kbit/s for stereo before Ogg overhead. All four inputs accept signed 16-bit and 24-bit mono or stereo samples at 44.1 or 48 kHz. For 24-bit input, the encoder keeps the most significant 16 bits of each sample before resampling or encoding. A windowed sinc filter resamples 44.1 kHz to 48 kHz and rounds duration to the nearest output sample. Input, decoded samples and resampled PCM must each fit within 64 MiB.

**HEVC.** Use .hevc, .h265 or .265 for Annex B. Raw HEVC → MP4 repackages video with signaled timing, including reordered pictures. MP4/MOV/MKV → HEVC extracts the video without sound or container timing. Raw playback or another remux may require timing information in the bitstream. For silent Y4M → MP4 append `--codec hevc` to choose H.265 over the default H.264. Both are lossy. Raw HEVC and HEVC-in-MP4 encoding use the ultrafast, zero-latency preset. MOV is input only.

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
| AAC ↔ M4A, MP3 or AAC-LC tracks to Opus | Corresponding audio container | Copy AAC packets unchanged |
| WAV, FLAC, AU, AIFF, AAC, M4A, MP4, MOV, MKV | MP3 | Experimental 320 kbit/s MPEG-1 Layer III. Video input uses one AAC track and omits video |
| Y4M or FFV1 MKV | MP4 | Encode H.264 video and retain an optional AAC-LC track from MKV |
| H.264 or HEVC in MKV or MOV | MP4 | Copy video and optional AAC-LC audio. Millisecond timing |
| MP4, MOV or MKV | Y4M | Decode silent H.264 or HEVC in presentation order. MKV also accepts FFV1 |
| MP4 or MOV | MKV | Copy H.264 or HEVC video and optional AAC-LC audio without re-encoding |

The MP3 encoder accepts mono or stereo at 32, 44.1 or 48 kHz. It reduces 24-bit PCM to 16 bits. This first implementation uses long blocks and a fixed bitrate. It passes synthetic tone, noise, channel separation and gapless length checks. Broadband material can have audible distortion. Keep the source and audition the result before use.

Use M4A when trimming matters. Raw AAC uses ADTS framing and cannot preserve gapless edits. Re-encoding MP3 adds another lossy generation. Exporting decoded audio to FLAC preserves the decoded samples. It cannot recover detail lost during earlier compression.

**Streaming MP3.** MP3 → WAV, AIFF, AU or FLAC accepts up to 2 GiB of input and 2 GiB of decoded PCM. A first pass checks packet boundaries and gapless trimming. The second pass decodes in windows. Leading tags and the first frame must fit in 16 MiB. WAV, AIFF and AU → MP3 also stream up to 2 GiB of input. For AAC, M4A and AAC-LC in MKV, MP4 or MOV, the MP3 encoder uses a rolling PCM window. Input and decoded PCM are limited to 2 GiB each. FLAC → MP3 and MP3 → AAC/M4A still require input and decoded PCM within 64 MiB each.

**Video with audio.** For MP4 ↔ MKV or MOV → MP4/MKV, use one H.264 or HEVC video track and at most one AAC-LC track. Use nonfragmented MP4 or MOV. MKV → MP4 indexes packet offsets, checks the video, then copies both tracks in half-second chunks with the MP4 index at the front. AAC delay and final padding are retained. For progressive constant-rate FFV1 v3 YUV420, the converter instead runs two H.264 encoding passes to measure and then write the frames. That path is lossy and uses more CPU. The MKV input and MP4 output limits are 2 GiB each.

**Camera orientation.** MP4, MOV and MKV support 90°, 180° and 270° rotations. Y4M output rotates the pixels, including both chroma planes and both bytes of 10-bit HEVC samples. Container copies keep the orientation in the display matrix or Matroska projection. Raw HEVC cannot carry the container rotation, so extraction refuses rotated tracks. Arbitrary angles, mirroring, scaling and spherical projections are unsupported.

For audio extraction, MKV can contain just AAC-LC or AAC-LC with one video track. The audio scan skips video payloads. Use unlaced blocks. For FFV1, AVC or HEVC video conversions, MKV input requires a finite Matroska segment, a default frame duration, millisecond timestamps and unlaced video SimpleBlocks. Audio must start at zero before any declared codec delay. Other codecs, extra tracks, subtitles or unusual edit lists may cause refusal. Use M4A to preserve supported AAC timing gaps. Track copies use millisecond timestamps. Check sync against the presentation timeline, since some readers expose AAC priming samples with negative timestamps. Metadata and chapters are omitted. Y4M cannot carry audio and conversions to Y4M reject movies with sound.

## Lossless media

```sh
convert.sh "recording.aiff" --to flac
convert.sh "master.flac" --to wav
convert.sh "frames.y4m" --to mkv
convert.sh "archive.mkv" --to y4m
```

Conversions between WAV, AIFF, AU and FLAC preserve integer samples, bit depth, channel count and sample rate. Inputs must be mono or stereo with a whole-number rate up to 384 kHz. Supported profiles include classic PCM WAV, common PCM WAVE_FORMAT_EXTENSIBLE layouts, FLAC, uncompressed AIFF and signed linear PCM AU. Tags, cues and other metadata are omitted. There is no resampling, float PCM or AIFF-C support.

All 12 lossless routes stream in bounded blocks. Input files and decoded PCM are limited to **2 GiB each**. The reader checks input size and identity before and after conversion. It accepts up to 65,536 RIFF or IFF chunks. FLAC decoding validates frame order, frame checksums and the complete sample count and audio signature when present. It accepts up to 4,096 metadata blocks within a 16 MiB header and uses a sliding 2 MiB frame search window. Leave the source unchanged and wait for the final success report before using the output.

Y4M carries silent video. The writer encodes lossless FFV1 v3 keyframes with slice checksums. The MKV → Y4M reader also accepts compatible FFV1 v3 streams with inter frames, H.264 and HEVC video. It rejects extra tracks, so attempting to convert a movie with audio fails before writing. A successful plan only checks the extension pair and file constraints. The codec and timing checks run during conversion.

- For encoding, use progressive, square-pixel, 8-bit planar 4:2:0 video with even dimensions of 16–4,096 pixels per axis. Y4M requires explicit `Ip`, `C420jpeg` or `C420`, and plain frame markers. The output assumes square pixels and JPEG chroma placement. Color, aspect and other metadata can be lost. Some readers warn that the FFV1 sample aspect ratio is unspecified.
- Use integer rates from 1 to 120 fps, or multiples of 1000/1001 up to 120000/1001. Each packet timestamp is rounded independently to milliseconds. The Y4M routes require the expected presentation timeline starting at zero. Variable frame rates and live streams are unsupported on these routes.
- Y4M → MKV and silent MP4, MOV or MKV → Y4M accept up to 2 GiB of input and one million frames. Y4M output is capped at 2 GiB. Reverse conversions index packet locations and decode one packet at a time. Other Y4M routes retain the 64 MiB and 10,000-frame limits.

## Ebooks

```sh
convert.sh "notes.txt" --to epub
convert.sh "guide.md" --to epub
convert.sh "book.epub" --to jsonl
convert.sh "book.epub" --to docx
convert.sh "book.epub" --to html
convert.sh "novel.fb2" --to md
```

TXT → EPUB creates one reflowable EPUB 3 chapter with one paragraph per line, a navigation document, the title “Converted text”, unspecified language, a content-derived identifier and a fixed build date for reproducible output.

Markdown → EPUB uses each line beginning with `# ` outside backtick or tilde fences as a chapter title. The first such title names the book. Leading text becomes an introduction. The table of contents follows the same order as the spine. Headings through level six survive. Lists, block quotes, emphasis, inline code and fenced code retain structure. Raw HTML is escaped. Link text remains and targets and images are omitted. No links or images are fetched. Limit the book to 512 chapters with chapter titles up to 4,096 bytes.

EPUB and uncompressed UTF-8 FictionBook (.fb2) can export HTML with supported local JPEG, PNG, WebP and GIF artwork embedded as PNG data URLs. Only the first image frame is kept. Missing, invalid and remote resources are omitted. HTML exports allow up to 256 images, 33,554,432 pixels and 32 MiB of encoded image data in total, with a 64 MiB HTML limit.

FB2 also exports TXT, Markdown, DOCX and EPUB. EPUB retains headings and chapter boundaries. EPUB → FB2 carries the first available title, creator and language. TXT → FB2 uses generic metadata. EPUB ↔ FB2 retains supported local body artwork as first-frame PNGs, reuses repeated references and carries alternative text when available. FB2 → EPUB also reads title, language and first author. Check covers, styling and unsupported images separately.

The EPUB reader follows the first package in META-INF/container.xml and reads linear XHTML spine items in order. JSON and JSONL give one record per spine item with a one-based `chapter`, the internal `path` and `text`. Markdown retains basic headings. DOCX contains plain paragraphs. Text exports omit images, styles, scripts and navigation. Whitespace and layout may change. The reader requires UTF-8 XML and plain relative paths. It rejects encrypted books, external chapter targets, parent traversal and repeated spine paths. EPUB uses the Office ZIP limits below.

## Working with documents

```sh
convert.sh "accounts.xlsx" --to json
convert.sh "accounts.xlsx" "second.csv" --sheet 2
convert.sh "orders.csv" --to xlsx
convert.sh "brief.docx" --to md
convert.sh "deck.pptx" --to txt
convert.sh "paper.pdf" --to jsonl
convert.sh "report.odt" --to md
convert.sh "slides.odp" --to txt
convert.sh "slides.pptx" --to html
```

**Excel and OpenDocument spreadsheets.** Use JSON for a full XLSX or ODS workbook. HTML exports also include every sheet by default. A result looks like `{"sheets":[{"name":"Orders","rows":[["id","qty"],["007","3"]]}]}`. All worksheets, including hidden sheets, are included in workbook order. Each sheet has rectangular rows of strings with missing cells padded to its widest row. Check for sensitive hidden values before sharing. Dates can be serial numbers. Formulas use saved results, which can be stale. A missing or empty formula result returns `uncached_formula`. There is no formula evaluation, number formatting or style reconstruction.

Use `--sheet N` with CSV, TSV, JSON, JSONL, HTML or a workbook conversion to read one worksheet. Numbering starts at 1 in workbook order and includes hidden sheets. A selected JSON export retains the same object shape with one entry in `sheets`. Without a selection, multiple worksheets return `multiple_sheets` for CSV, TSV, JSONL and XLSX ↔ ODS. JSONL uses the first row as unique, nonempty keys. Opening a CSV or TSV in another program can cause formula-like text to be interpreted. When converting a rectangular CSV or TSV to XLSX, the writer stores every field as literal text on Sheet1. ODS output also writes literal text on Sheet1. Cross-format exports keep the selected sheet’s values and lose formulas, styles and other sheets. ODS dates and times use raw strings, booleans use TRUE or FALSE and untyped trailing padding is omitted.

**Office interchange.** Convert DOCX ↔ ODT or export slides from PPTX to DOCX or ODT, and ODP to DOCX. TXT also writes ODT. Word-processing documents retain supported headings, paragraphs, tabs, explicit breaks and table grids. Slides start on new pages. Spans can become blank cells and nested tables become paragraphs. ODT and ODP also export structural HTML. Images, notes and original styling are omitted. Check page layout manually.

**OpenDocument.** ODT and ODP extract text and Markdown in document or slide order. Headings, spans, explicit spacing, tabs and line breaks are read. Tables and lists are flattened. Notes, annotations, embedded objects and tracked deletions are skipped. The ZIP must have matching mimetype and manifest entries and an unencrypted content.xml.

**Document HTML.** DOCX keeps headings, nested tables, column spans and manual page breaks. PPTX separates slides and positions unrotated boxes when explicit coordinates are available. Missing, grouped or rotated coordinates can fall back to XML order. PDF exports one preformatted text section per page. These exports omit images and cannot reproduce exact page layout.

**Word and PowerPoint.** Extract nonempty paragraphs in XML order, including text in table cells. Markdown preserves common Word heading levels and adds slide headings in presentation order. The extractor skips speaker notes, images and document headers and footers. TXT separates table cells with tabs. Markdown uses pipe tables with the first row as a header. Nested tables flatten into their enclosing cells. Word headings may inherit an outline level through up to 16 style links. Common Wingdings and Symbol marks are mapped, and an unknown symbol becomes �. Lists and styling are flattened. Complex shapes, revision markup and alternate content may affect reading order or yield duplicate text. TXT → DOCX creates a plain document with one paragraph per line.

**PDF.** The reader follows Tf font selections among up to 64 page fonts. Supported combinations include WinAnsi, MacRoman, common Differences glyph names and ToUnicode maps. It follows content stream order, which may differ from visual reading order in columns. ToUnicode support covers fonts with fixed-width one-byte codes or two-byte Type0 Identity-H. Maps can use bfchar or bfrange, ligatures and UTF-16 surrogate pairs. Arbitrary encodings and text in XObjects remain limited. No OCR. JSON is an array of records like `{"page":1,"text":"Introduction"}`. JSONL writes one record per page. Markdown adds page headings. Page numbering starts at 1 and includes empty pages. When no page has usable text the command exits with code 6 and writes nothing. The new structured and Markdown exports allow up to 64 MiB of decoded streams and 16 MiB of raw text. Check the source visually before relying on extracted text.

**Office package limits.** The reader supports common ZIP-based OOXML files with conventional part locations, UTF-8 XML and internal relationships. It never follows external links. Encrypted documents, legacy binary files and full layout rendering are unsupported. The reader limits input to 8 MiB, 4,096 parts, 16 MiB per part and 64 MiB total expanded data. Worksheet limits are 100,000 rows, 16,384 columns and 500,000 cells after padding, with up to 16 MiB of cell values per sheet. The writer accepts up to 32,767 UTF-16 units per cell and limits generated document or worksheet XML to about 16 MiB.

## Limits worth checking

- This development build was tested on Apple Silicon and in Linux containers. Use trusted files. There is no sandbox, signature or notarization for public distribution. Maximum input is 2 GiB on the 103 streaming routes above, 64 MiB on other audio, video, image, archive and PDF routes, and 8 MiB otherwise. Decoded audio on non-streaming MPEG routes and expanded byte streams are capped at 64 MiB. Peak RAM can exceed these limits.
- The CLI creates outputs exclusively with private permissions and refuses final-component input symlinks. Parent directories must already exist. Interruption or disk failure during a write may leave an incomplete new file. Verify contents before deleting any originals.
- Raster conversion uses 8-bit channels and at most 16,777,216 pixels. Still outputs default to the first frame. Color profiles and metadata are dropped. TIFF and JPEG readers apply image orientation. JPEG is lossy at quality 90. JPEG, PBM, PGM and PPM require opaque input. GIF reduces colors and alpha when needed. PBM thresholds luminance at 128. PGM writes grayscale. Farbfeld expands each channel to 16 bits.
- PDF extraction is limited to compatible text streams without OCR or complete font mapping. Review the text.
- CSV and TSV to JSON or JSONL require unique nonempty headers and uniform row widths. All cell values are strings. JSONL skips blank lines. TOML dates, times and nonfinite floats become strings. Captions require full hour timestamps, numeric or absent identifiers, and simple text. Layout settings are unsupported.
- Office layout and 3D scene support are partial. Archive contents stay in memory. Track progress with [ROADMAP.md](ROADMAP.md).

## Build from source

The build uses [Blood v0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23), a locked package graph and Clang. The first package fetch requires network access. On Ubuntu 24.04 ARM64, use the Linux Blood release and system Clang 18. Skip the Homebrew exports below. On the development Mac, Apple Clang 16 failed to link. Homebrew LLVM 20 worked.

```sh
export PATH="/opt/homebrew/opt/llvm@20/bin:$PATH"
export CC=/opt/homebrew/opt/llvm@20/bin/clang
./scripts/build.sh
python3 -m pip install -r tests/requirements.txt  # in a test virtual environment
python3 tests/core.py
python3 tests/installer.py
python3 tests/verify.py
python3 tests/limits.py
python3 tests/streaming.py
```

The 30-direction suite uses PyMuPDF, Pillow, Office libraries and FFmpeg as independent test tools. Run `python3 tests/core.py /absolute/path/to/convert.sh` to validate an installed binary. The three release ZIPs and their SHA-256 files go in `dist/`. Run `./scripts/make-installer.sh` after verifying all three. Run `python3 tests/installer.py dist/convert-sh-0.1.0-alpha.19-install.sh` to check local installation and tamper rejection. The generated installer expects the ZIP files as release assets tagged `v0.1.0-alpha.19` for future remote downloads.

The build runs type checking, lint and Blood tests. Optional external checks use Pandoc 3 with JSON API 1.23, xlrd, libmobi, heif-convert, odfpy and Poppler when available. The independent test harness uses Python 3, the Office libraries in `tests/requirements.txt`, FFmpeg (with libx264, libx265, libvpx, libaom-av1, libvorbis, libopus and libmp3lame), FFprobe and zstd for fixtures and reference decoding. It runs the converter with an empty executable search path, compares actual coverage to the CLI registry and tests installation under a temporary prefix. The separate POSIX streaming suite needs about 3 GiB of temporary storage. It compares a six-minute variable-bitrate MP3 with independent decoding, checks AAC trimming and packet copies, compares large video frames and packet hashes, verifies sample hashes across large conversions and tests cleanup after a write failure. The archive includes the [upstream notices](notices/).

The project uses the [MIT license](LICENSE). See the [Bloodmpeg source notes](vendor/README.md) for third-party code, version pins and local adaptations.
