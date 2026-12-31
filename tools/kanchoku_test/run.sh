#!/bin/bash
# 漢直の判定（src/Kanchoku.swift）のテスト
set -e
cd "$(dirname "$0")/../.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
swiftc src/Engine.swift src/Kanchoku.swift src/KanchokuTable.swift tools/kanchoku_test/main.swift -o "$T/test"
"$T/test" resources/kanchoku/naginata_kanchoku.json "${1:-tools/kanchoku_test/roman_table_sample.txt}"
