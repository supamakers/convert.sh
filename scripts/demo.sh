#!/bin/sh
# Run a small pilot with disposable local inputs in a new directory.
set -eu
if [ "$#" -gt 1 ]; then echo 'Usage: ./scripts/demo.sh [absolute-path-to-convert.sh]' >&2; exit 2; fi
bin=${1:-"$(cd "$(dirname "$0")/.." && pwd)/dist/convert.sh"}
case "$bin" in /*) ;; *) echo "Provide an absolute binary path" >&2; exit 2 ;; esac
work=$(mktemp -d "${TMPDIR:-/tmp}/convert-demo.XXXXXXXX")
printf 'Inspect the files in %s\n' "$work"
cd "$work"
printf '# Flight report\n\nRunway inspection complete.\n' > report.md
printf 'code,city\n0007,London\n0012,Paris\n' > cities.csv
"$bin" doctor
"$bin" formats --core --from csv
"$bin" plan batch report.md cities.csv --to pdf
test ! -e report.pdf && test ! -e cities.pdf || exit 1
"$bin" batch report.md cities.csv --to pdf
"$bin" report.pdf recovered.txt
grep -q 'Runway inspection complete' recovered.txt
"$bin" cities.csv --to json
grep -q '"0007"' cities.json
"$bin" cities.csv --to xlsx
"$bin" cities.xlsx restored.csv
grep -q '0012' restored.csv
"$bin" report.md --to docx
"$bin" report.docx restored.txt
grep -q 'Runway inspection complete' restored.txt
echo 'Document and spreadsheet checks passed.'
