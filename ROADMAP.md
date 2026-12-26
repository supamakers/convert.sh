# convert.sh roadmap

The project prioritizes trusted local files, a consistent JSON interface and native Blood code. Each conversion must be usable by a shell-capable agent without a server. No external media engine is bundled.

## Milestones

1. **Native core · alpha.1** — 30 canonical labels, 120 tested directions. Expand samples beyond synthetic fixtures, including damaged files, wide tables, gradients and mixed scripts. Verify Linux x86-64 and ARM64 builds before distributing them.
2. **Agent document workflows · alpha.2** — 33 canonical labels, 134 tested directions. Native Word, Excel and PowerPoint support and page-based PDF exports landed. Next, add explicit sheet selection, more real-world document fixtures, better font mapping and reading order checks. Cross-platform testing remains open.
3. **Audio and video · alpha.3** — 37 canonical labels, 146 tested directions. WAV, AIFF, AU and FLAC interchange preserves 16-bit and 24-bit samples. Y4M and single-track FFV1 v3 Matroska interchange passes independent frame, timestamp and duration checks. Keep any optional C or OS codec bridges outside the native-only executable.
   - **Streaming PCM · alpha.4** — nine routes now accept WAV, AIFF and AU inputs up to 2 GiB, including frame-by-frame FLAC encoding. Coverage remains 37 labels and 146 directions.
   - **Compressed media · alpha.5** — 41 labels, 177 tested directions. MP3 decoding, AAC-LC decoding and encoding, MP4 audio extraction and H.264/AAC MP4 → MKV packet copying. The remux tests compare both tracks against the source, including presentation times.
   - **Next** — add incremental FLAC decoding with frame boundary detection and whole-stream integrity checks. Stream video remuxing and expand synchronization tests to longer recordings. Evaluate a native MP3 encoder separately.
4. **Rendering and specialist formats** — add vector graphics, Office layout, additional image encodings, ebooks and 3D formats as validated readers and writers become available.

## How to count support

Use the source and destination label, preserve meaningful codec presets and normalize aliases. A new CLI command or alias is not a new format. Test each direction with representative inputs. Count declared pairs, passing samples, partial fidelity and unsupported cases separately. A successful example is not full format coverage.

For each addition, update the registry and conversion implementation together. Add a positive file, a negative case and a check using a different reader where available. Document dropped properties and failure conditions. Keep test-only dependencies outside the executable. Review upstream licensing before adopting new packages.
