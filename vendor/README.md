# Bloodmpeg source provenance

These workspace members use the [MIT-licensed Bloodmpeg source at f1d9c8c](https://github.com/HarjjotSinghh/bloodmpeg/tree/f1d9c8c057e4ca782f37001e9663264dd3584112). Copyright (c) 2026 Harjot Singh Rana. The [upstream license](../notices/Bloodmpeg-MIT.txt) accompanies both the sources and the binary.

We use a reduced workspace because the upstream MP4 packages combine in-memory APIs with file services. The local members have empty host capability lists. Their manifests target the root workspace and pin the external Blood dependencies in the lockfile.

- `mp4read` includes the in-memory parser from `mp4read/src/mp4read.blood` and the two PCM track detection functions from `mp4read/src/mov.blood`. This version rejects a PCM track during MP4 remux to prevent silent audio loss.
- `mp4write` includes `mp4write/src/mp4write.blood`. It exposes the existing AVC keyframe check for the MKV writer.
- `aacenc` includes the upstream production sources in `aacenc/src` with a mutable iterator in the frame writer for Blood 0.0.23 lint compatibility.
- `mp3file` adapts the scanner and decode path of `mp3/src/mp3.blood` to return PCM, enforce a 64 MiB decode limit and exclude the foreign encoder service and adapter.

The build also fetches the pinned AAC and MP3 decoders, shared helpers and Matroska writer directly from that commit. The upstream Matroska package declares filesystem operations for separate streaming APIs. The CLI uses its in-memory `mux_tracks` function. No C adapters are built.

For updates, review upstream changes against the pinned revision, retain the local restrictions and run the full interoperability and streaming tests.
