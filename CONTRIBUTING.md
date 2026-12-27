# Contributing to convert.sh

A small input that exposes a missing character, a lost frame or a damaged identifier is especially useful. Start with an issue describing the result that should change. Use a synthetic file or a sample you may redistribute. Never post a private document, access token, machine path or copyrighted media you cannot share. For security issues follow [SECURITY.md](SECURITY.md).

## A first change

1. Pick one input and one output. Look up the pair in `src/registry.blood` and follow its engine in `src/main.blood`.
2. Reproduce the issue with a small test in `tests/`. Compare decoded content with an independent reader, including the property you care about. File size alone is insufficient.
3. Add a rejection case. Check that the original and any existing output survive a failure. Keep runtime conversions local, without external programs. Keep test-only tools in tests.
4. Run the commands below. Report the platform, checks you ran, any skipped checks and known losses in the pull request. Update [the reference](docs/formats.md) and the [agent guidance](skills/convert-sh/references/formats.md) if behavior changes.
5. Keep existing third-party notices. Document source, exact revision and license for any new dependency or adapted code. Submit only material you have the right to contribute under the project’s MIT license.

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
