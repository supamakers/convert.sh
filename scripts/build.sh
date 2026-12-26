#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
blood pkg fetch
blood check
blood lint
blood test
blood build --frozen convertsh.main --release -o dist/convert.sh
dist/convert.sh doctor
