#!/usr/bin/env bash
# 合成《摩奴法论》：zh/ -> 标题归一 -> 单一 Markdown -> EPUB
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/dist"
mkdir -p "$OUT"

python3 -I "$ROOT/tools/normalize.py" "$ROOT/zh" "$ROOT/build/normalized"

cat "$ROOT"/build/normalized/摩奴法论-[0-9][0-9].md > "$OUT/摩奴法论-全文.md"
echo "已合并 $(grep -c '^# ' "$OUT/摩奴法论-全文.md") 章"

if command -v pandoc >/dev/null 2>&1; then
  pandoc "$OUT/摩奴法论-全文.md" \
    -o "$OUT/摩奴法论.epub" \
    --toc --toc-depth=2 --split-level=1 \
    --metadata lang=zh-Hans \
    --metadata title="摩奴法论" \
    --metadata author="摩奴 造" \
    --epub-title-page=true \
    -f markdown+pipe_tables+footnotes+raw_html
  echo "EPUB -> $OUT/摩奴法论.epub"
else
  echo "（未装 pandoc，跳过 EPUB。Markdown 已生成于 $OUT）"
fi
