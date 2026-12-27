# convert.sh

[![Listed on blood.so](https://blood.so/badges/supamakers--convert.sh.svg)](https://blood.so/project/supamakers--convert.sh/?utm_source=github&utm_medium=badge)

**A local file converter for AI agents and people who use a terminal.** Written in [Blood](https://github.com/anomalyco/blood). One executable handles the conversion. It runs offline without launching FFmpeg, LibreOffice or a conversion server.

[Try it in your browser](https://convert.sh) · [Download the alpha](https://github.com/supamakers/convert.sh/releases/tag/v0.1.0-alpha.19) · [Format reference](docs/formats.md) · [Build from source](CONTRIBUTING.md#build-from-source)

![A CSV converted to JSON with the leading zeros in the city codes preserved](docs/demo.gif)

Give an agent a file and it can **discover available outputs, plan a conversion without writing anything, then check a JSON result**. The CLI refuses to overwrite an existing destination.

**Alpha 0.1.0-alpha.19** has 30 core conversions and 1,034 experimental directions across 93 format labels. A direction means one input and one output. Some labels represent byte encodings. Support depends on the file contents, codec and layout. Use trusted files only. The CLI has no sandbox.

The [browser edition](https://convert.sh/#tools) offers 100 conversions with downloadable input and output examples. [Compare the browser and CLI](https://convert.sh/compare/browser-vs-cli) for a single file or a batch.

## Install with your agent

Paste this into Codex or Claude Code on a supported computer.

> Install convert.sh for this agent using https://convert.sh/install.md and verify it with a test conversion.

The [setup guide](install.md) lets the agent choose the correct package, check its SHA-256 digest and install the CLI and its skill. You can include a conversion in the same request. Your agent may ask for permission to download or write files.

Then try “Turn clip.mp4 into a GIF and keep the original.” If the agent hasn't discovered the skill yet, ask it to use convert.sh or start a new session. You don't need to type a special command.

## Try it in 30 seconds

Start with [CSV to JSON](https://convert.sh/csv-to-json) and select **Try a sample file**. Check the first station ID in the result. The leading zeros in `0004` survive because the converter treats CSV fields as strings.

The browser uses Blood compiled to WebAssembly. The web app supports the 30 core directions with a 32 MiB input limit and a 64 MiB output limit. The CLI also supports streaming on selected routes.

## Install the CLI

Use a trusted [release](https://github.com/supamakers/convert.sh/releases/tag/v0.1.0-alpha.19). Inspect the installer before running it if you prefer. This command downloads the complete versioned script to a temporary directory and runs it only after a successful download.

```sh
(d=$(mktemp -d) && cd "$d" && curl -fLsS --proto '=https' --proto-redir '=https' https://github.com/supamakers/convert.sh/releases/download/v0.1.0-alpha.19/convert-sh-0.1.0-alpha.19-install.sh -o install.sh && sh install.sh)
```

The installer checks the matching ZIP against its embedded SHA-256 digest. You need `unzip` and either `shasum` or `sha256sum`. For offline installation, save the installer and platform ZIP in the same directory and run the installer from there. For a manual trial, unpack the ZIP and run `./scripts/demo.sh` without installing.

| Platform | Download | Notes |
| --- | --- | --- |
| macOS, Apple Silicon | [arm64 ZIP](https://github.com/supamakers/convert.sh/releases/download/v0.1.0-alpha.19/convert-sh-0.1.0-alpha.19-darwin-arm64.zip) | No distribution signature or notarization. Build from source if your system blocks it. |
| Ubuntu 24.04, ARM64 | [arm64 ZIP](https://github.com/supamakers/convert.sh/releases/download/v0.1.0-alpha.19/convert-sh-0.1.0-alpha.19-linux-arm64.zip) | Tested in a container |
| Ubuntu 24.04, x86-64 v3 | [x86_64 ZIP](https://github.com/supamakers/convert.sh/releases/download/v0.1.0-alpha.19/convert-sh-0.1.0-alpha.19-linux-x86_64.zip) | Experimental. Packaged binary tested under emulation. |

The default executable is `~/.local/bin/convert.sh`. Set an absolute `PREFIX` for a different location. The installer leaves your shell configuration alone. If needed, add the default directory to the current session.

```sh
export PATH="$HOME/.local/bin:$PATH"
convert.sh doctor
```

## Run a conversion

In a fresh directory, convert a CSV with two zero-padded city codes.

```sh
printf 'code,city\n0007,London\n0012,Paris\n' > cities.csv
convert.sh formats --core --from csv
convert.sh plan cities.csv --to json
convert.sh cities.csv --to json
cat cities.json
```

```json
[{"code":"0007","city":"London"},{"code":"0012","city":"Paris"}]
```

Planning checks the route, paths and size limits. It does not decode the file. Check the exit status and read the result before using it.

```sh
convert.sh photo.webp photo.png
convert.sh notes.md notes.docx
convert.sh recording.wav recording.mp3
convert.sh plan batch first.jpg second.png --to pdf
```

## Give your agent the skill

For a first install with agent support, append `--codex`, `--claude` or both to the **sh install.sh** invocation above. Alternatively, from an extracted distribution run this instead of the CLI-only install.

```sh
./install.sh --codex --claude
```

The installer leaves existing files and skills untouched. To upgrade or change the selected skills, move the old executable and installed skill directories aside first. To uninstall, remove only those installed paths.

| Option | Skill directory |
| --- | --- |
| `--codex` | `~/.agents/skills/convert-sh` or `$CODEX_HOME/skills/convert-sh` |
| `--claude` | `~/.claude/skills/convert-sh` or `$CLAUDE_CONFIG_DIR/skills/convert-sh` |
| `--skill-dir /absolute/skills` | `/absolute/skills/convert-sh` |

Ask for conversions in plain English. Optional shortcuts are `$convert-sh` in Codex and `/convert-sh` in Claude Code. Other shell-capable agents can follow [SKILL.md](skills/convert-sh/SKILL.md).

> Convert cities.csv to JSON in the same folder. Plan it first and use a core route. Check that both city codes still have four digits. Leave the original alone.

## The 30 core conversions

| Workflow | Count | Directions and limits |
| --- | ---: | --- |
| Images | 8 | JPG ↔ PNG, JPG ↔ WebP, PNG ↔ WebP, JPG or PNG → PDF. JPG needs opaque pixels. One image per PDF. |
| Text extraction | 6 | PDF, DOCX or PPTX → Markdown or TXT. Readable text only. No OCR. Check reading order. |
| Document generation | 4 | Markdown → HTML, DOCX or PDF. HTML → Markdown. Basic styles and limited PDF glyphs. |
| Tables | 6 | CSV ↔ XLSX, CSV ↔ JSON, JSON ↔ JSONL. Use matching columns, unique headings and one worksheet. |
| Media | 6 | MOV → MP4, MP4 → MP3, GIF or JPG, WAV or M4A → MP3. Check codec compatibility. GIF drops audio. |

Use `convert.sh formats --core` for this set or `convert.sh formats` for the entire catalog. The JSON `tier` reports `core` or `experimental` on successful plans and conversions. Read the [full reference](docs/formats.md) for error codes, input limits and fidelity notes.

## How it works

[The registry](src/registry.blood) maps extensions to engines. [The CLI](src/main.blood) checks paths, selects a bounded or streaming implementation and returns structured results. The project uses Blood packages and adapted [Bloodmpeg components](vendor/README.md). Independent software including FFmpeg and Pillow reads test outputs to check interoperability.

### Reproduce an example

- [Run the same CSV through native Blood and WebAssembly](https://convert.sh/blog/blood-native-and-webassembly) and compare the output bytes.
- [Give Claude Code or Codex a conversion task](https://convert.sh/blog/claude-code-codex-file-conversion) and check the plan, result and overwrite protection.
- [Investigate an MP4 that tripped the GIF pixel limit](https://convert.sh/blog/blood-file-converter) with an eight-second test clip.

See the [reproducible benchmarks](docs/benchmarks.md), [roadmap](ROADMAP.md), [contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md). Licensed under [MIT](LICENSE) with [third-party notices](notices/).
