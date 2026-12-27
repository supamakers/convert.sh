# convert.sh roadmap

The project prioritizes trusted local files, a consistent JSON interface and native Blood code. Each conversion must be usable by a shell-capable agent without a server. No external media engine is bundled.

## Milestones

1. **Native core · alpha.1** — 30 canonical labels, 120 tested directions. Fixtures now include damaged files, wide tables, gradients, mixed scripts and archives from independent tools. Verify each platform before distributing it.
2. **Agent document workflows · alpha.2** — 33 canonical labels, 134 tested directions. Native Word, Excel and PowerPoint support and page-based PDF exports landed. See alpha.14 for worksheet selection, font handling and reading order checks.
3. **Audio and video · alpha.3** — 37 canonical labels, 146 tested directions. WAV, AIFF, AU and FLAC interchange preserves 16-bit and 24-bit samples. Y4M and single-track FFV1 v3 Matroska interchange passes independent frame, timestamp and duration checks. Keep any optional C or OS codec bridges outside the native-only executable.
   - **Streaming PCM · alpha.4** — nine routes now accept WAV, AIFF and AU inputs up to 2 GiB, including frame-by-frame FLAC encoding. Coverage remains 37 labels and 146 directions.
   - **Compressed media · alpha.5** — 41 labels, 177 tested directions. MP3 decoding, AAC-LC decoding and encoding, MP4 audio extraction and H.264/AAC MP4 → MKV packet copying. The remux tests compare both tracks against the source, including presentation times.
   - **Native media, archives and graphics · alpha.6** — 49 labels, 262 tested directions. Experimental MP3 encoding, silent H.264 MP4 encoding and decoding, FFV1 MKV → MP4, streaming FLAC input, ZIP and TAR repacking, SVG rendering, ICO, TGA and farbfeld input.
   - **MOV, Matroska and MP3 streaming · alpha.7** — 50 labels, 279 tested directions. MOV input, MKV and MOV audio extraction, reverse H.264 remuxing and FFV1 → H.264 with AAC retained. Seven MP3 routes stream in bounded windows. Six-minute audio and independent container fixtures are tested.
   - **Streaming, video codecs and EPUB · alpha.8** — 55 labels, 308 tested directions. Fifty routes stream, including AAC-LC, H.264 MP4/MOV → MKV and Y4M → FFV1. Native VP8, VP9, Opus and raw HEVC support is directional. EPUB 3 creation and linear XHTML reading landed.
   - **Native codec options and large reverse conversions · alpha.9** — 55 labels, 318 tested directions. 55 routes accept 2 GiB inputs. HEVC container support, WebM audio preservation, native lossless VP9 and AV1 keyframes, AV1 decoding, experimental mono Opus encoding and streaming MP4, MOV and MKV → Y4M.
   - **Stereo and inter-frame video · alpha.10** — 55 labels, 319 tested directions. 57 routes accept 2 GiB inputs. Stereo Opus, lossless VP9 and AV1 previous-frame prediction, streaming MKV → MP4 with AAC, HEVC in MKV and quarter-turn camera orientation.
   - **Streaming audio and camera files, GIF and TIFF · alpha.11** — 56 labels, 332 tested directions. 69 routes accept 2 GiB inputs. MKV audio extraction, streaming MOV → MP4, streaming AAC-LC → MP3, 44.1 kHz Opus input, GIF frame selection and ZIP export, and classic TIFF reading.
   - **Image sequences, orientation and FLAC · alpha.12** — 56 labels, 346 tested directions. 69 routes accept 2 GiB inputs. Native TIFF encoding, page selection and ZIP export, animated WebP frame selection and ZIP export, JPEG EXIF correction and FLAC → Opus.
   - **Netpbm, animation and PCM · alpha.13** — 57 labels, 385 tested directions. 69 routes accept 2 GiB inputs. PGM and PBM reading, APNG selection and ZIP export, animated GIF → lossless WebP and 24-bit WAV, AIFF and AU → Opus.
   - **Animation and PAM · alpha.14** — 61 labels, 422 tested directions. 69 routes accept 2 GiB inputs. GIF and WebP write APNG, APNG writes animated WebP, and PAM supports input and output. GIF writing still produces one frame.
4. **Rendering and specialist formats · alpha.14** — Simple CSS selectors and built-in ASCII labels in SVG, OBJ/STL/OFF mesh interchange, Markdown chapters and navigation in EPUB, XLSX sheet selection, Word and PowerPoint tables, inherited Word headings, PDF WinAnsi and MacRoman decoding. Archive checks now include a pip wheel, native tar, Git archives, streamed ZIP entries and malformed directories.

5. **Agent exports and document fidelity · alpha.15** — 67 canonical labels and 508 conversion directions. Added 35 short-video frame routes, six compressed-audio to Opus routes, animated GIF output, subtitle transcripts, JSON tables, XZ input, archive listings, PLY, GLB, multilingual SVG labels, OpenDocument and FictionBook reading, document HTML, richer EPUB structure and single-font PDF glyph overrides. The 69 larger streaming routes remain unchanged.

6. **Larger frame exports and interchange · alpha.16** — 74 formats and 620 directions. 99 routes accept 2 GiB inputs. Added adaptive GIF palettes, video → GIF, indexed frame extraction, HEVC container frames, MPEG-1/2 elementary video and broadcast audio. Added GLB import and vertex attributes, styled SVG spans and Hebrew labels, ODS interchange, workbook HTML, single-font PDF ToUnicode maps, ebook artwork in HTML, timed JSON → captions, table rendering and tabular archive listings.

7. **Media and document interchange · alpha.17** — 78 formats and 695 directions. Added 24 animation exports, 19 MPEG stream routes, two MPEG encoders, 12 scene conversions, 10 archive inventory exports and eight Office routes. Added surround WAV interchange with Dolby audio, mixed-font PDF text and EPUB ↔ FB2 artwork. The 99 streaming routes retain their 2 GiB input limit.

8. **Publishing, containers and batch conversion · alpha.18** — 93 canonical formats and 1,064 directions. 103 routes accept 2 GiB input. Added QuickTime and MPEG program stream writers, AVI, FLV, ASF stream copying, variable-timing MP4/MOV exports, synchronized WebM, Vorbis, ALAC, single-picture AVIF and HEIC, legacy Office readers, BIFF8 writing, flat OpenDocument text, Pandoc JSON, MOBI 6 output, editable decks, PDF creation and simple page previews, ebook and rich text interchange, structured data and ordered batch results.

9. **Core pilot · alpha.19** — Freeze the catalog at 1,064 directions and prioritize 30 for first use. The CLI reports tiers. The core suite verifies content, planning, overwrite refusal and malformed files. A checksum-pinned installer supports Codex, Claude Code and custom skill directories.

## Public alpha criteria

Invite five testers to try three supported tasks each on trusted files. Aim for five independent installs and at least 14 usable outputs from 15 supported tasks. Resolve any crash, overwritten input or silent corruption before publishing. Test the actual download on a clean Mac and a native x86-64 Linux machine, or flag unverified builds as experimental. Review notices, history and issue intake before changing visibility. No new conversion categories are needed for this pilot.

## What remains open

- **Media** — Native WMV and WMA decoding and encoding, JPEG XL, gridded HEIC, alpha and HDR, additional program stream codecs, variable-rate WebM input and explicit final frame duration. Extend AVI beyond the current classic subset.
- **Publishing** — General PDF graphics and fonts, OCR, CJK PDF output, editable document layout and charts, recalculation, HUFF/CDIC ebooks, binary Word output and AZW3 output. Keep the limits of text reflow and simple image previews visible to agents.

- **Fidelity** — Full bidirectional and complex-script SVG shaping, automatic Office pagination, multi-column PDF reading order, text in PDF XObjects, workbook styling and ebook cover handling.
- **Breadth** — Additional glTF materials and UV sets, multi-program audio, HEVC transport to MP4, longer animation exports and larger WebM/IVF inputs remain open. Most scene formats, specialist document types and many media codecs still need native readers or writers.
- **Portability** — Repeat the full catalog and streaming checks on each release platform. Linux container tests do not establish compatibility with every CPU, system runtime or distribution.

## How to count support

Use the source and destination label, preserve meaningful codec presets and normalize aliases. A new CLI command or alias is not a new format. Test each direction with representative inputs. Count declared pairs, passing samples, partial fidelity and unsupported cases separately. A successful example is not full format coverage.

For each addition, update the registry and conversion implementation together. Add a positive file, a negative case and a check using a different reader where available. Document dropped properties and failure conditions. Keep test-only dependencies outside the executable. Review upstream licensing before adopting new packages.
