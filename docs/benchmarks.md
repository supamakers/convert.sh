# End-to-end CLI timings

One Apple M4 Pro running macOS 27.3, arm64, with the 9,974,743-byte alpha.19 release binary. These measurements are a local baseline. Hardware, file contents and system load affect results. They do not measure browser latency or compare competing tools.

| Conversion | Generated input | Median of 11 runs |
| --- | --- | ---: |
| CSV → JSON | 10,000 rows with zero-padded IDs and quoted commas | 4.754 ms |
| PDF → TXT | 50 pages with 1,500 lines and 50 titles | 3.436 ms |
| Markdown → DOCX | 100 sections with bold text | 4.088 ms |
| PNG → WebP | 1920 × 1080 opaque RGB pattern | 23.755 ms |

The [script](../scripts/benchmark.py) makes deterministic fixtures, runs each case once to warm up, then starts a separate process per measurement. Timing includes process startup, input reads, conversion, writing a new destination and collecting stdout. It excludes fixture creation and independent output checks. The converter runs with an empty executable search path. Every iteration checks the CLI report and decoded output. The image comparison requires matching RGB pixels.

With [test dependencies](../tests/requirements.txt) installed, run the following from the source root.

```sh
python3 scripts/benchmark.py --runs 11 --exe /absolute/path/to/convert.sh
```

See [all measured times, byte counts and the binary digest](benchmark-m4-pro.json). The test data is synthetic. For example, the WebP is larger than the patterned PNG. Test your own files before drawing conclusions about compression or speed.
