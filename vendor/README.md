# Bloodmpeg source provenance

These workspace members use the [MIT-licensed Bloodmpeg source at f1d9c8c](https://github.com/HarjjotSinghh/bloodmpeg/tree/f1d9c8c057e4ca782f37001e9663264dd3584112). Copyright (c) 2026 Harjot Singh Rana. The [upstream license](../notices/Bloodmpeg-MIT.txt) accompanies both the sources and the binary.

We use a reduced workspace because the upstream MP4 packages combine in-memory APIs with file services. The local members have empty host capability lists. Their manifests target the root workspace and pin the external Blood dependencies in the lockfile.

- `mkvread` adapts the in-memory reader from `mkvread/src/mkvread.blood` to accept H.264 in decode order alongside the original FFV1 support. The local reader restricts track timing, segment size and interlacing and retains AAC timing and trim data.
- `mp4read` includes the in-memory parser from `mp4read/src/mp4read.blood` and the two PCM track detection functions from `mp4read/src/mov.blood`. This version rejects a PCM track during MP4 remux to prevent silent audio loss.
- `mp4write` includes `mp4write/src/mp4write.blood`. It exposes the existing AVC keyframe check for the MKV writer.
- `aacenc` includes the upstream production sources in `aacenc/src` with a mutable iterator in the frame writer for Blood 0.0.23 lint compatibility.
- `mp3file` adapts the scanner and decode path of `mp3/src/mp3.blood` for incremental frame scanning and decoding with gapless trims. The in-memory entry point caps decoded PCM at 64 MiB. The file streaming caller enforces the separate 2 GiB limit. The foreign encoder service and adapter are excluded.
- The native MP3 writer in `src/mp3_encode.blood` uses a filter bank and Huffman table in `src/mp3_bank.blood` adapted from `mp2enc/src/filter.blood` and `mp3dec/src/codes.blood`. The Info tag writes the compatibility marker `LavfBlood` for gapless readers that recognize the Lavf prefix. The encoder runs entirely in Blood.
- `mp4read/src/packet_index.blood` exposes the existing sample table readers against a standalone movie metadata box. Frame extraction indexes only the video track so unrelated audio codecs do not block a still. Remuxing continues to check the audio track. The adapted audio index is shared with whole-file extraction. `mp4write/src/audio_header.blood` adapts the size-based track and entry functions from upstream `audiostream.blood` for AAC-LC.
- `mkvwrite` uses the upstream core, extras and tracks modules with pure cluster planning and serialization functions in place of path-based streaming. The CLI owns file creation, descriptors and cleanup.
- `opusdec` contains the upstream production sources with an explicit clone of the comb filter parameters for Blood 0.0.23. `opus` contains the Ogg module and the decoding subset of `opus.blood`, limited to 64 MiB of mono or stereo PCM. The dynamic library loader and native adapter are excluded.
- `webm` uses the upstream production sources with VP8 frame identification, IVF and WebM identifiers and keyframe validation added. It uses the local Opus packet reader.

The alpha.9 additions use the same pin and license.

- `hevcinfo` uses the pure Annex B description, bit reader, NAL splitter and picture ordering functions from `hevc/src`. The host decoder and C bindings are excluded. The local limits are 64 MiB and one million pictures.
- `mp4write/src/hevc.blood` exposes the upstream HEVC prefix, packet and configuration validators. The local MP4 reader distinguishes avc1, hvc1 and hev1. The Matroska reader now has a descriptor-independent video index. The WebM writer can emit Matroska and preserve an Opus track.
- The local VP9 and AV1 writers use selected probability tables, scans, prediction and transform logic adapted from `vp9dec/src` and `av1dec/src`. The arithmetic writers and coefficient encoding run in Blood. The mono Opus encoder in `opusdec/src/encode.blood` shares the upstream CELT allocation, energy and pulse models with the decoder. The local Opus package wraps its packets in Ogg.

The alpha.10 changes use the same Bloodmpeg sources and MIT notice.

- The VP9 and AV1 writers use additional decoder probability tables for previous-frame prediction. The CELT writer uses the decoder allocation routine to select dual stereo and emits the silence flag for zero input.
- The Matroska video index includes HEVC and AAC packet locations, delay and final padding. The new MP4 movie planner reuses track timing, sample tables and layout code without accumulating packet payloads.
- The MP4 reader validates quarter-turn matrices. Container copies translate those rotations to and from Matroska projection roll. The CLI rotates decoded YUV planes for display.

In alpha.11 the Matroska index can scan just the AAC track and skip video payloads. The MP4 layout planner now retains the source HEVC sample entry tag when streaming MOV into MP4. Both changes extend the existing pinned sources. GIF extraction uses the Blood image package. The TIFF decoder and PCM resampler are local implementations.

The build also fetches the pinned AVC encoder and decoder, AAC, Layer II and Layer III decoders, VP8 encoder and decoder, VP9 and AV1 decoders, HEVC decoder and writer and shared helpers directly from that commit. The VP9, AV1 and HEVC implementations use the Blood task pool. No C adapters are built.

The incremental FLAC signature verifier in `src/flac_checksum.blood` comes from `flac/md5.blood` in the locked Blood package. Only the namespace, header comment and visibility were adapted. See the [Blood license](../notices/Blood-MIT.txt).

Alpha.17 adds the production sources of `mpeg2enc` and `tswrite` from the same pinned Bloodmpeg revision. The local manifests select the locked JPEG and MPEG-2 dependencies, enable scheduling for MPEG-2 and use our existing MP4 reader. The transport table, PES and H.264 readers in `src/transport_read.blood` adapt sections of upstream `app/tsin.blood`. Local code checks complete packets, a stable program map, continuity and constant presentation timing. See the Bloodmpeg MIT notice in `notices/`.

Alpha.18 adds the production Blood sources for `avi`, `flv`, `alac`, `vorbis` and `vorbisenc` from the same revision. The QuickTime writer in `mp4write/src/qt.blood` adapts the Bloodmpeg MOV code to rewrite an indexed movie without loading its media payload. The ALAC reader and writer adapt `app/codec_mp4.blood` and `app/codec_alac.blood`. The Vorbis writer adapts `app/enc_ogg.blood` and `app/enc_vorbis.blood`. Local WebM muxing can use explicit presentation timestamps. The upstream MIT notice applies to these sources and adaptations.

For updates, review upstream changes against the pinned revision, retain the local restrictions and run the full interoperability and streaming tests.
