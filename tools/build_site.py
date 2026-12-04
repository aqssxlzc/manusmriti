#!/usr/bin/env python3
"""《摩奴法论》/《实利论》在线阅读站生成器。

用法: build_site.py <项目根目录>

自动识别仓库所收的书:
  zh/摩奴法论-NN.md   -> 摩奴法论，12 章，No. 1–12
  zh/实利论-*.md      -> 实利论，按现有译稿卷次分页（15 卷，12 个文件）

设计沿用《欲经》站点的经典文献编排：每卷/章独立成页，页首署卷次与题名，
全书目次、页内细目、前后页导航、译名表与底本说明单列。

输出 docs/ 可直接作 GitHub Pages 发布目录。
"""
import glob
import html
import os
import re
import shutil
import subprocess
import sys

import markdown

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                       os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ZH = os.path.join(ROOT, "zh")
NORM = os.path.join(ROOT, "build", "normalized")
TOOLS = os.path.join(ROOT, "tools")
OUT = os.path.join(ROOT, "docs")
CH_OUT = os.path.join(OUT, "ch")
SITE_URL = os.environ.get("BOOK_SITE_URL", "")

sys.path.insert(0, TOOLS)
from wrap_scripts import wrap_line  # noqa: E402

MD = markdown.Markdown(extensions=["tables", "sane_lists", "attr_list"])
BOOK = {}

SECTION_IDS = {
    "题解": ("sec-intro", "题解"),
    "译文": ("sec-body", "译文"),
    "校注": ("sec-collation", "校注"),
    "新增术语": ("sec-terms", "新增术语"),
    "底本与体例": ("sec-apparatus", "底本与体例"),
    "题名": ("sec-title", "题名"),
}

FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" fill="#f7f3ea"/>
<rect x="7" y="4.5" width="18" height="23" fill="none" stroke="#8a3d22" stroke-width="2"/>
<path d="M11 11h10M11 16h10M11 21h6" stroke="#8a3d22" stroke-width="1.5" stroke-linecap="square"/>
</svg>
"""

CN = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
      "六": 6, "七": 7, "八": 8, "九": 9}

# 合并卷文件的卷题（原文件一级标题只写「第五卷、第六卷」等，无卷名）
ARTHA_MERGED_TITLES = {
    "实利论-05-06": "拔除荆棘 · 曼荼罗之本",
    "实利论-08-09": "灾厄 · 出征",
    "实利论-10-11": "战阵 · 团体",
    "实利论-12-13": "使者 · 谋战 · 策反 · 密术",
    "实利论-14-15": "密法 · 论典之术",
}

# 侧栏用的短卷标
ARTHA_SHORT = {
    "实利论-01": "卷一", "实利论-02a": "卷二上", "实利论-02b": "卷二下",
    "实利论-03": "卷三", "实利论-04": "卷四", "实利论-05-06": "卷五·六",
    "实利论-07a": "卷七上", "实利论-07b": "卷七下", "实利论-08-09": "卷八·九",
    "实利论-10-11": "卷十·十一", "实利论-12-13": "卷十二·十三",
    "实利论-14-15": "卷十四·十五",
}


def esc(s):
    return html.escape(s, quote=True)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def cn2int(s):
    s = s.strip()
    if s.isdigit():
        return int(s)
    if "十" in s:
        a, _, b = s.partition("十")
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s, 0)


def to_cn(n):
    digits = "零一二三四五六七八九"
    if n < 10:
        return digits[n]
    if n < 20:
        return "十" + (digits[n - 10] if n > 10 else "")
    return digits[n // 10] + "十" + (digits[n % 10] if n % 10 else "")


def split_head_body(text):
    """返回 (一级标题, 副题斜体行, 正文)。"""
    lines = text.split("\n")
    i = next((k for k, l in enumerate(lines) if l.startswith("# ")), None)
    if i is None:
        return "", "", text
    h1 = lines[i].strip()
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    original = ""
    if i < len(lines):
        s = lines[i].strip()
        if re.match(r"^\*[^*].*\*$", s):
            original = s.strip("*").strip()
            i += 1
    return h1, original, "\n".join(lines[i:]).strip()


def md_to_html(text):
    text = "\n".join(wrap_line(l) for l in text.split("\n"))
    # 经句/颂编号：只替换〔N〕本身，保留其外围的 ** 加粗配对
    text = re.sub(r"〔([\d.]+[a-z]*)〕",
                  lambda m: f'<span class="sn">〔{m.group(1)}〕</span>', text)
    MD.reset()
    out = MD.convert(text)
    out = re.sub(r"(<table>.*?</table>)", r'<div class="table-wrap">\1</div>',
                 out, flags=re.S)
    return out


def wrap_sections(body_html):
    heads = [(m, re.sub(r"<[^>]+>", "", m.group(1)).strip())
             for m in re.finditer(r"<h3>(.*?)</h3>", body_html, re.S)]
    known = [(m, t) for m, t in heads if t in SECTION_IDS]
    if not known:
        return body_html, []
    out, toc, cursor = [], [], 0
    for i, (m, title) in enumerate(known):
        end = known[i + 1][0].start() if i + 1 < len(known) else len(body_html)
        cls, _ = SECTION_IDS[title]
        toc.append((cls, title))
        out.append(body_html[cursor:m.start()])
        out.append(f'<section class="sec {cls}" id="{cls}">')
        out.append(f'<h3 class="sec-title">{title}</h3>')
        out.append(body_html[m.end():end])
        out.append("</section>")
        cursor = end
    out.append(body_html[cursor:])
    return "".join(out), toc


def add_h4_ids(body_html):
    items = []

    def repl(m):
        i = len(items) + 1
        title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        items.append((f"h{i}", title))
        return f'<h4 id="h{i}">{m.group(1)}</h4>'

    return re.sub(r"<h4>(.*?)</h4>", repl, body_html, flags=re.S), items


def parse_manu(path):
    h1, original, body = split_head_body(read(path))
    m = re.match(r"^#\s*《摩奴法论》第\s*([一二三四五六七八九十0-9]+)\s*章[　\s]*(.*)$", h1)
    if not m:
        raise ValueError(f"无法解析摩奴章题: {h1} ({path})")
    no = cn2int(m.group(1))
    title = m.group(2).strip() or f"第{to_cn(no)}章"
    return dict(kind="manu", cid=f"{no:02d}", no=no,
                label=f"第{to_cn(no)}章", title=title, original=original,
                body_md=body, file=path)


def parse_artha(path):
    h1, original, body = split_head_body(read(path))
    cid = os.path.basename(path)[:-3]
    rest = re.sub(r"^#\s*《实利论》\s*", "", h1).strip()
    label, _, title = rest.partition("　")
    label, title = label.strip(), title.strip()
    title = re.sub(r"[　\s]*汉译$", "", title)
    if not label:
        label, title = title, ""
    if not title:
        title = ARTHA_MERGED_TITLES.get(cid, label)
    return dict(kind="artha", cid=cid, no=None,
                label=label, short=ARTHA_SHORT.get(cid, label),
                title=title, original=original,
                body_md=body, file=path)


def page(title, body, depth=0, desc="", cls="", extra_head=""):
    p = "../" if depth else ""
    return f"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="book">
<link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{p}assets/site.css">
{extra_head}
</head>
<body class="{cls}">
<a class="skip" href="#main">跳到正文</a>
<header class="site-head">
  <a class="brand" href="{p}index.html"><span class="brand-cn">{esc(BOOK['title'])}</span><span class="brand-sa">{esc(BOOK['latin'])}</span></a>
  <nav aria-label="站点导航">
    <a href="{p}index.html">目次</a>
    <a href="{p}glossary.html">译名</a>
    <a href="{p}sources.html">底本</a>
    <a href="{p}full.html">全帙</a>
  </nav>
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
  <p>《{esc(BOOK['title'])}》{esc(BOOK['latin'])} · 梵译中</p>
  <p>本站由 <code>tools/build_site.py</code> 自 <code>zh/</code> 各篇生成；正文以译稿为准。</p>
  <p>梵文原典为公有领域文献；译文与校注归本书译者。</p>
</footer>
</body>
</html>
"""


def build_index(chapters, book):
    items = []
    for ch in chapters:
        if book["kind"] == "manu":
            items.append(
                f'<li><a href="ch/{ch["cid"]}.html">'
                f'<span class="no">No. {ch["no"]}</span>'
                f'<span class="cn">{esc(ch["label"])}</span>'
                f'<span class="t">{esc(ch["title"])}</span></a></li>')
        else:
            t = ch["title"] if ch["title"] != ch["label"] else ""
            items.append(
                f'<li><a href="ch/{ch["cid"]}.html">'
                f'<span class="no">{esc(ch["label"])}</span>'
                f'<span class="t">{esc(t)}</span></a></li>')
    refs = [("glossary.html", "译名对照表", "全书统一译名，梵文、IAST 与中译三列"),
            ("sources.html", "底本与校勘", "电子底本、编号体例与使用许可")]
    if book.get("extra"):
        refs.insert(2, ("appendix.html", book["extra"][0], book["extra"][1]))
    refs.append(("full.html", "全帙连排", "全书单页，适打印或离线保存"))
    ref_html = "\n".join(
        f'<li><a href="{h}">{esc(t)}</a><span>{esc(d)}</span></li>'
        for h, t, d in refs)
    head = ("No. 1–%d 为章次；正文〔章.颂〕为底本编号，二者不混用。" % len(chapters)
            if book["kind"] == "manu" else
            "下列为现有译稿的卷次；正文〔书.章.节〕为 Kangle 编号。")
    first = chapters[0]
    first_label = f'No. {first["no"]}' if book["kind"] == "manu" else first["label"]
    body = f"""
<div class="home">
<header class="masthead">
  <p class="eyebrow">梵译中全书</p>
  <h1>{esc(book['title'])}</h1>
  <p class="latin">{esc(book['latin'])}</p>
  <p class="byline">{esc(book['author'])}</p>
  <p class="byline-sub">{esc(book['subtitle'])}</p>
</header>

<section class="intro" aria-label="导读">
  {book['intro']}
</section>

<section class="frontmatter" aria-label="卷首">
  <a class="lead-link" href="ch/{first['cid']}.html"><span>{esc(first_label)} 起读</span><strong>{esc(first['title'])}</strong></a>
  <a class="lead-link" href="glossary.html"><span>译名</span><strong>对照表</strong></a>
</section>

<section class="toc" aria-labelledby="toc-title">
  <div class="section-head"><h2 id="toc-title">目次</h2>
  <p class="note">{esc(head)}</p></div>
  <section class="toc-book">
  <h3><span class="part-no">{esc(book['part_heading'])}</span>{esc(book['part_note'])}</h3>
  <ol class="toc-list">
{''.join(items)}
  </ol>
  </section>
</section>

<section class="refs-sec" aria-labelledby="refs-title">
  <h2 id="refs-title">附卷</h2>
  <ul class="refs">
{ref_html}
  </ul>
</section>

<section class="colophon" aria-labelledby="colophon-title">
  <h2 id="colophon-title">版本</h2>
  <dl>
    <dt>底本</dt><dd>{esc(book['source_line'])}</dd>
    <dt>校勘参</dt><dd>{esc(book['source_ref'])}</dd>
    <dt>在线</dt><dd>{esc(SITE_URL) if SITE_URL else 'GitHub Pages'}</dd>
  </dl>
</section>
</div>
"""
    return page(f"{book['title']} · 梵译中全书", body, depth=0, cls="home-page",
                desc=book["desc"])


def build_chapter(ch, prev_ch, next_ch, siblings, book):
    body_html = md_to_html(ch["body_md"])
    body_html, sectoc = wrap_sections(body_html)
    body_html, h4items = add_h4_ids(body_html)

    siblings_html = []
    for s in siblings:
        cur = ' aria-current="page"' if s["cid"] == ch["cid"] else ""
        s_label = (f'No. {s["no"]}' if book["kind"] == "manu"
                   else s.get("short", s["label"]))
        s_title = s["title"] if s["title"] != s["label"] else ""
        if len(s_title) > 20:
            s_title = s_title[:20] + "…"
        siblings_html.append(
            f'<li><a href="{s["cid"]}.html"{cur}><span class="no">{esc(s_label)}</span>'
            f'{esc(s_title)}</a></li>')

    sec_links = "".join(f'<a href="#{a}">{esc(t)}</a>' for a, t in sectoc)
    ftoc = ""
    if h4items:
        lis = "".join(f'<li><a href="#{a}">{esc(t)}</a></li>' for a, t in h4items)
        ftoc = (f'<details class="chapter-toc"><summary>本页细目（{len(h4items)}）</summary>'
                f'<ol>{lis}</ol></details>')

    folio = f'No. {ch["no"]}' if book["kind"] == "manu" else ch["label"]
    series = ch["label"] if book["kind"] == "manu" else "十五卷"
    head_bits = [
        f'<p class="folio">{esc(book["title"])}　·　{esc(folio)}</p>',
        f'<p class="series">{esc(series)}</p>',
        f'<h1>{esc(ch["title"])}</h1>',
    ]
    if ch["original"]:
        head_bits.append(f'<p class="original">{esc(ch["original"])}</p>')

    pager = '<nav class="pager" aria-label="前后页">'
    for prev, cls in ((prev_ch, "prev"), (next_ch, "next")):
        if prev:
            p_label = f'No. {prev["no"]}' if book["kind"] == "manu" else prev["label"]
            pager += (f'<a class="{cls}" href="{prev["cid"]}.html">'
                      f'<span>{esc(p_label)}</span><strong>{esc(prev["title"])}</strong></a>')
        else:
            pager += "<span></span>"
    pager += "</nav>"

    title = (f'No. {ch["no"]} · {ch["label"]} {ch["title"]} — {book["title"]}'
             if book["kind"] == "manu" else
             f'{ch["label"]} · {ch["title"]} — {book["title"]}')
    body = f"""
<div class="layout">
  <article class="text">
    <header class="text-head">
      {''.join(head_bits)}
    </header>
    <nav class="sec-toc" aria-label="本章小目">{sec_links}</nav>
    {ftoc}
    {body_html}
    {pager}
  </article>
  <aside class="aside" aria-label="全书目次">
    <p class="aside-title">{esc(book['aside_title'])}</p>
    <ol class="aside-list">
      {''.join(siblings_html)}
    </ol>
    <a class="aside-all" href="../index.html">全书目次</a>
  </aside>
</div>
"""
    return page(title, body, depth=1, cls="chapter-page",
                desc=f'{ch["label"]}{ch["title"]}，{book["title"]}梵译中。')


def build_doc_page(text, title, cls, desc, wide=False, folio=""):
    h1, original, body = split_head_body(text)
    body_html = md_to_html(body)
    body_html, sectoc = wrap_sections(body_html)
    body_html, _ = add_h4_ids(body_html)
    sec_links = "".join(f'<a href="#{a}">{esc(t)}</a>' for a, t in sectoc)
    layout = "layout wide" if wide else "layout"
    body = f"""
<div class="{layout}">
  <article class="text">
    <header class="text-head">
      <p class="folio">{esc(folio or cls)}</p>
      <h1>{esc(title)}</h1>
      {f'<p class="original">{esc(original)}</p>' if original else ''}
    </header>
    {f'<nav class="sec-toc" aria-label="本页小目">{sec_links}</nav>' if sec_links else ''}
    {body_html}
    <nav class="pager"><a class="prev" href="index.html"><span>返回</span><strong>全书目次</strong></a><span></span></nav>
  </article>
</div>
"""
    return page(f"{title} — {BOOK['title']}", body, depth=0, cls=cls, desc=desc)


def build_full(chapters, book):
    parts = []
    for ch in chapters:
        folio = f'No. {ch["no"]}' if book["kind"] == "manu" else ch["label"]
        parts.append(f'<article class="full-chapter" id="{ch["cid"]}">')
        parts.append(f'<p class="folio">{esc(folio)}</p>')
        parts.append(f'<h2>{esc(ch["title"])}</h2>')
        if ch["original"]:
            parts.append(f'<p class="original">{esc(ch["original"])}</p>')
        parts.append(md_to_html(ch["body_md"]))
        parts.append("</article>")
    body = f"""
<div class="layout">
  <article class="text full-text">
    <header class="text-head">
      <p class="folio">全帙</p>
      <h1>{esc(book['title'])}</h1>
      <p class="byline">{esc(book['author'])}</p>
      <p class="compare">全书连排，含{esc(book['subtitle'])}。适打印或离线保存；页面较大，建议在桌面端打开。</p>
    </header>
    {''.join(parts)}
  </article>
</div>
"""
    return page(f"全帙 — {book['title']}", body, depth=0, cls="full-page",
                desc=f"{book['title']}梵译中全书单页连排。")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    global BOOK
    manu_files = sorted(glob.glob(os.path.join(ZH, "摩奴法论-[0-9][0-9].md")))
    artha_files = sorted(glob.glob(os.path.join(ZH, "实利论-*.md")))
    if manu_files:
        BOOK = {
            "kind": "manu",
            "title": "摩奴法论",
            "latin": "MANUSMṚTI",
            "author": "摩奴 造",
            "subtitle": "十二章",
            "part_heading": "全书",
            "part_note": "按章次",
            "aside_title": "全书目次",
            "source_line": "GRETIL《Manusmṛti》，Kullūka 本参校 Medhātithi 本",
            "source_ref": "数据 Yano / Ikari（2020）；编号依底本「章.颂」",
            "desc": "《摩奴法论》梵译中全书：十二章，逐颂编号，附译名对照表与底本说明。",
            "intro": ("<p>《摩奴法论》（Manusmṛti）是印度法论传统的核心文本，托名人类始祖摩奴。现存约二千七百颂，分十二章，论创造与传承、四姓与四住期、王法、诉讼与刑罚、婚姻与继承、布施赎罪与业报解脱，是理解古代印度社会制度与宗教伦理的基础文献。</p>"
                      "<p>本译直接译自梵文底本，逐颂标〔章.颂〕编号，可回检 GRETIL 校本。校注记录底本讹字、异读与 Kullūka、Medhātithi 两本的编次差异；无问题则不设校注，不为凑数编造。</p>"),
            "extra": ("附：三要两段", "《摩奴法论》2.224 与 4.176 两处三要论述的校读"),
        }
        chapters = [parse_manu(p) for p in manu_files]
        chapters.sort(key=lambda c: c["no"])
        for i, ch in enumerate(chapters, 1):
            ch["no"] = i
    else:
        BOOK = {
            "kind": "artha",
            "title": "实利论",
            "latin": "ARTHAŚĀSTRA",
            "author": "考底利耶 造",
            "subtitle": "十五卷 · 一百五十章",
            "part_heading": "全书",
            "part_note": "按现有译稿卷次",
            "aside_title": "全书目次",
            "source_line": "GRETIL《Kauṭilīya Arthaśāstra》，Kangle 校订本（University of Bombay, 1969）",
            "source_ref": "数据 Tokunaga（1992，京都 Joint Seminar 1993 校）；编号依 Kangle「书.章.节」",
            "desc": "《实利论》梵译中全书：十五卷一百五十章，逐节编号，附译名对照表与底本说明。",
            "intro": ("<p>《实利论》（Arthaśāstra）为考底利耶（Kauṭilya）所造，是古印度政治、经济、军事与外交的集大成之作，十五卷一百五十章。全书论王者治国、官吏职守、法制与刑赏、密探与外交、战争与联盟，兼及度量衡、税收、矿冶、商贸、农牧等实务，是「三要」传统中「利」的经典。</p>"
                      "<p>本译直接译自 Kangle 校订本，逐节标〔书.章.节〕编号，保留底本于节号后所附的字母后缀（如 1.1.3a），不并、不改。校注记录底本讹字、异读与句读疑难；无问题则不设校注。</p>"),
            "extra": None,
        }
        chapters = [parse_artha(p) for p in artha_files]

    if not chapters:
        sys.exit("找不到译稿文件")

    # 归一标题层级（与成书同一流程）
    subprocess.run([sys.executable, os.path.join(TOOLS, "normalize.py"), ZH, NORM],
                   check=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    # 正文取归一后的稿；题名与副题沿用原解析
    for ch in chapters:
        norm_path = os.path.join(NORM, os.path.basename(ch["file"]))
        src = norm_path if os.path.exists(norm_path) else ch["file"]
        h1, original, body = split_head_body(read(src))
        ch["body_md"] = body
        if original:
            ch["original"] = original

    if os.path.isdir(CH_OUT):
        shutil.rmtree(CH_OUT)
    os.makedirs(CH_OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, "assets", "fonts"), exist_ok=True)

    for i, ch in enumerate(chapters):
        prev_ch = chapters[i - 1] if i > 0 else None
        next_ch = chapters[i + 1] if i + 1 < len(chapters) else None
        write(os.path.join(CH_OUT, f"{ch['cid']}.html"),
              build_chapter(ch, prev_ch, next_ch, chapters, BOOK))

    write(os.path.join(OUT, "index.html"), build_index(chapters, BOOK))
    write(os.path.join(OUT, "glossary.html"),
          build_doc_page(read(os.path.join(ROOT, "glossary.md")),
                         "译名对照表", "reference-page",
                         "本书统一译名：梵文、IAST 与中译。", wide=True, folio="译名"))
    write(os.path.join(OUT, "sources.html"),
          build_doc_page(read(os.path.join(ROOT, "sources.md")),
                         "底本与校勘", "reference-page",
                         "本书的电子底本、编号体例与使用许可。", wide=True, folio="底本"))
    if BOOK["kind"] == "manu":
        write(os.path.join(OUT, "appendix.html"),
              build_doc_page(read(os.path.join(ZH, "摩奴法论-三要两段.md")),
                             "三要两段", "appendix-page",
                             "《摩奴法论》2.224 与 4.176 两处三要论述的校读。",
                             wide=False, folio="附卷"))
    write(os.path.join(OUT, "full.html"), build_full(chapters, BOOK))

    write(os.path.join(OUT, "404.html"), page(
        "页面不存在 — " + BOOK["title"],
        '<div class="layout"><article class="text"><header class="text-head">'
        '<p class="folio">404</p><h1>此页不存在</h1></header>'
        '<p>请自<a href="index.html">全书目次</a>再寻。</p></article></div>',
        depth=0, cls="notfound-page", desc="页面不存在"))

    shutil.copy(os.path.join(TOOLS, "site.css"), os.path.join(OUT, "assets", "site.css"))
    for fn in ("NotoSerif-Regular.ttf", "NotoSerif-Bold.ttf",
               "NotoSansDevanagari-Regular.ttf"):
        src = os.path.join(ROOT, "fonts", fn)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(OUT, "assets", "fonts", fn))
    write(os.path.join(OUT, "favicon.svg"), FAVICON_SVG)
    write(os.path.join(OUT, ".nojekyll"), "")
    write(os.path.join(OUT, "robots.txt"), "User-agent: *\nAllow: /\n")

    urls = ["index.html", "glossary.html", "sources.html", "full.html"] + \
           [f"ch/{c['cid']}.html" for c in chapters]
    if BOOK["kind"] == "manu":
        urls.insert(2, "appendix.html")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f"  <url><loc>{SITE_URL}/{u}</loc></url>")
    sm.append("</urlset>")
    write(os.path.join(OUT, "sitemap.xml"), "\n".join(sm) + "\n")

    missing = [c["cid"] for c in chapters
               if not os.path.exists(os.path.join(CH_OUT, f"{c['cid']}.html"))]
    print(f"{BOOK['title']}：{len(chapters)} 页 → {CH_OUT}")
    print(f"缺页: {missing or '无'}")


if __name__ == "__main__":
    main()
