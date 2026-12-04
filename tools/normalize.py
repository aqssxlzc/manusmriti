#!/usr/bin/env python3
"""统一标题层级。

各译手对「题解／译文／校注／新增术语」四节用的层级不一（有 `##` 有 `###`），
合并成书后目录会参差。此脚本把四节一律规范到 `###`，其下的层级随之平移；
一级标题（`# `，即章／卷题）不动。

用法： python -I normalize.py <zh 目录> <输出目录>
"""
import os
import re
import sys

H = re.compile(r"^(#{1,6})(\s)")
SECTIONS = ("题解", "译文", "校注", "新增术语", "底本与体例", "题名")


def section_level(text):
    """取「题解」所在的层级，作为基准。"""
    for line in text.split("\n"):
        m = H.match(line)
        if m and len(m.group(1)) >= 2 and line[m.end():].lstrip().startswith("题解"):
            return len(m.group(1))
    return None


def normalize(text):
    """返回 (规范后的文本, 变动描述)；无需变动时描述为 ''。"""
    base = section_level(text)
    if base is None:
        return text, ""
    shift = 3 - base
    moved = []
    if shift:
        moved.append("%+d 级" % shift)
    out = []
    for line in text.split("\n"):
        m = H.match(line)
        if m:
            lvl = len(m.group(1))
            if lvl == 1:
                pass                       # 章／卷题不动
            elif lvl < base:
                # 比「四节」还浅的中间层，实为四节之下的错位标题
                line = "#" * (base + 1) + line[lvl:]
                if "错位标题降级" not in moved:
                    moved.append("错位标题降级")
            else:
                line = "#" * min(6, max(2, lvl + shift)) + line[lvl:]
        out.append(line)
    return "\n".join(out), "、".join(moved)


def main(srcdir, outdir):
    os.makedirs(outdir, exist_ok=True)
    moved = 0
    for name in sorted(os.listdir(srcdir)):
        if not name.endswith(".md"):
            continue
        text = open(os.path.join(srcdir, name), encoding="utf-8").read()
        out, what = normalize(text)
        if what:
            moved += 1
            print("  %s：%s" % (name, what))
        open(os.path.join(outdir, name), "w", encoding="utf-8").write(out)
    print("共 %d 个文件，其中 %d 个作过层级平移" %
          (len([n for n in os.listdir(srcdir) if n.endswith('.md')]), moved))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
