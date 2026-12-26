# Bloodmpeg source provenance

These workspace members use the [MIT-licensed Bloodmpeg source at f1d9c8c](https://github.com/HarjjotSinghh/bloodmpeg/tree/f1d9c8c057e4ca782f37001e9663264dd3584112). Copyright (c) 2026 Harjot Singh Rana. The [upstream license](../notices/Bloodmpeg-MIT.txt) accompanies both the sources and the binary.

We use a reduced workspace because the upstream MP4 packages combine in-memory APIs with file services. The local members have empty host capability lists. Their manifests target the root workspace and pin the external Blood dependencies in the lockfile.

- `mkvread` adapts the in-memory reader from `mkvread/src/mkvread.blood` to accept H.264 in decode order alongside the original FFV1 support. The local reader restricts track timing, segment size and interlacing and retains AAC timing and trim data.
- `mp4read` includes the in-memory parser from `mp4read/src/mp4read.blood` and the two PCM track detection functions from `mp4read/src/mov.blood`. This version rejects a PCM track during MP4 remux to prevent silent audio loss.
- `mp4write` includes `mp4write/src/mp4write.blood`. It exposes the existing AVC keyframe check for the MKV writer.
- `aacenc` includes the upstream production sources in `aacenc/src` with a mutable iterator in the frame writer for Blood 0.0.23 lint compatibility.
- `mp3file` adapts the scanner and decode path of `mp3/src/mp3.blood` for incremental frame scanning and decoding with gapless trims. The in-memory entry point caps decoded PCM at 64 MiB. The file streaming caller enforces the separate 2 GiB limit. The foreign encoder service and adapter are excluded.
- The native MP3 writer in `src/mp3_encode.blood` uses a filter bank and Huffman table in `src/mp3_bank.blood` adapted from `mp2enc/src/filter.blood` and `mp3dec/src/codes.blood`. The Info tag writes the compatibility marker `LavfBlood` for gapless readers that recognize the Lavf prefix. The encoder runs entirely in Blood.

The build also fetches the pinned AVC encoder and decoder, AAC, Layer II and Layer III decoders, shared helpers and Matroska writer directly from that commit. The AVC package declares scheduler access for its batch API. The CLI decodes frames sequentially. The upstream Matroska package declares filesystem operations for separate streaming APIs. The CLI uses its in-memory `mux_tracks` function. No C adapters are built.

The incremental FLAC signature verifier in `src/flac_checksum.blood` comes from `flac/md5.blood` in the locked Blood package. Only the namespace, header comment and visibility were adapted. See the [Blood license](../notices/Blood-MIT.txt).

For updates, review upstream changes against the pinned revision, retain the local restrictions and run the full interoperability and streaming tests.
