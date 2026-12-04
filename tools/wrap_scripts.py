#!/usr/bin/env python3
"""把天城体片段与「含梵文变音符的拉丁转写词」包进带类名的 span，
以便 EPUB 用内嵌字体渲染（中文字体多不含这些字符）。

  धर्मार्थकामेभ्यो नमः   -> <span class="sa">धर्मार्थकामेभ्यो नमः</span>
  saṃprayoga             -> <span class="iast">saṃprayoga</span>
  kāma                   -> 不动（ā 常见，中文字体有）

只处理纯文本区：反引号代码块、HTML 标签、Markdown 链接地址一律跳过
（代码块内的靠 CSS 的字体回退，见 fonts/book.css）。

用法: wrap_scripts.py <输入.md>  （输出到 stdout）
"""
import re, sys

# 中文字体（MiSans 系）所缺、必须换字体的字符
PROBLEM = set("ṛṝḷṃḥṇṭḍṣṅṚṜḶṂḤṆṬḌṢṄ")
DEVA = re.compile(r"[ऀ-ॿ]+(?:[ \t]+[ऀ-ॿ]+)*")
LATN = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ̀-ͯ'’\-]+")
# 需要保护、不做替换的区段
PROTECT = re.compile(
    r"`[^`\n]*`"                     # 行内代码
    r"|\]\([^)\n]*\)"                # 链接地址部分
    r"|<[^>\n]*>"                    # HTML 标签
)

def wrap_plain(text):
    text = DEVA.sub(lambda m: f'<span class="sa">{m.group(0)}</span>', text)

    def latn(m):
        tok = m.group(0)
        if any(ch in PROBLEM for ch in tok):
            return f'<span class="iast">{tok}</span>'
        return tok

    return LATN.sub(latn, text)

def wrap_line(line):
    out, last = [], 0
    for m in PROTECT.finditer(line):
        out.append(wrap_plain(line[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(wrap_plain(line[last:]))
    return "".join(out)

def main():
    src = open(sys.argv[1], encoding="utf-8").read()
    sys.stdout.write("\n".join(wrap_line(l) for l in src.split("\n")))

if __name__ == "__main__":
    main()
