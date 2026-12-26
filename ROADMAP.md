# convert.sh roadmap

The project prioritizes trusted local files, a consistent JSON interface and native Blood code. Each conversion must be usable by a shell-capable agent without a server. No external media engine is bundled.

## Milestones

1. **Native core · alpha.1** — 30 canonical labels, 120 tested directions. Expand samples beyond synthetic fixtures, including damaged files, wide tables, gradients and mixed scripts. Verify Linux x86-64 and ARM64 builds before distributing them.
2. **Agent document workflows · alpha.2** — 33 canonical labels, 134 tested directions. Native Word, Excel and PowerPoint support and page-based PDF exports landed. Next, add explicit sheet selection, more real-world document fixtures, better font mapping and reading order checks. Cross-platform testing remains open.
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
   - **Next** — preserve animation in GIF → APNG, WebP → APNG and APNG → WebP. Add PAM image input and PAM image output.
4. **Rendering and specialist formats** — expand SVG styling and text rendering, add Office layout, richer ebook structure and 3D formats, and test interoperability on real-world archives.

## How to count support

Use the source and destination label, preserve meaningful codec presets and normalize aliases. A new CLI command or alias is not a new format. Test each direction with representative inputs. Count declared pairs, passing samples, partial fidelity and unsupported cases separately. A successful example is not full format coverage.

For each addition, update the registry and conversion implementation together. Add a positive file, a negative case and a check using a different reader where available. Document dropped properties and failure conditions. Keep test-only dependencies outside the executable. Review upstream licensing before adopting new packages.
