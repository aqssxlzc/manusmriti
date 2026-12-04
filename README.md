# 摩奴法论 · 梵译中

《摩奴法论》（Manusmṛti）十二章的梵译中全书，逐颂标〔章.颂〕编号，附题解、校注、新增术语、译名对照表与底本说明。

**在线阅读：<https://aqssxlzc.github.io/manusmriti/>**

**下载 EPUB**：<https://github.com/aqssxlzc/manusmriti/releases/latest>（当前发行版 `v.1.0.0-20261205`）

## 内容

| 章 | 题名 | 编号 |
|---|---|---|
| 第一章 | 创造 | 1.1–1.119 |
| 第二章 | 诸法之源与梵行学童之行持 | 2.1–2.249 |
| 第三章 | 娶妻与居家 | 3.1–3.286 |
| 第四章 | 居家者之戒行 | 4.1–4.260 |
| 第五章 | 论食物之禁忌与净不净 | 5.1–5.169 |
| 第六章 | 林居与出家 | 6.1–6.97 |
| 第七章 | 王法 | 7.1–7.255 |
| 第八章 | 诉讼与刑罚 | 8.1–8.420 |
| 第九章 | 夫妻、妇女与继承之法 | 9.1–9.336 |
| 第十章 | 四姓之业与混种姓 | 10.1–10.131 |
| 第十一章 | 布施、赎罪法与苦行 | 11.1–11.265 |
| 第十二章 | 业与果报·三德与解脱 | 12.1–12.126 |

体例：

- 逐颂译出，句末标〔章.颂〕，可回检 GRETIL 校本与各家印本；
- 校注记录底本讹字、异读、句读疑难，以及 Kullūka、Medhātithi 两本的编次差异；无问题则不设校注；
- 附《三要两段》（2.224、4.176 两处三要论述的校读）、译名对照表与底本说明。

## 底本

- **正文**：GRETIL《Manusmṛti》，Kullūka 本（Shastri 1983）参校 Medhātithi 本（Calcutta 1967）。
- **数据**：Yano / Ikari，2020-01-16。
- **编号**：依底本「章.颂」。

底本的电子本有独立许可（CC BY-NC-SA 4.0），详见 `sources.md`。原典本身属公有领域。

## 仓库结构

```
zh/               分章中文译稿（摩奴法论-01…12）
build/packets/    各章工作包（梵文原文与编号）
build/normalized/ 标题层级归一后的稿
txt/              可用底本文本
src/              底本原始电子本（XML／TXT）
tools/            归一、合并、站点生成脚本
docs/             生成的在线阅读站（GitHub Pages 发布目录）
dist/             合并全文与 EPUB
fonts/            网页与 EPUB 用字体
BRIEF.md          译例与工作说明
sources.md        底本、编号与许可
glossary.md       全书统一译名表
```

本仓库自 `trivarga`（三要文献合集）拆出，只收《摩奴法论》。

## 构建

### 在线阅读站

依赖 Python 3 与 [Python-Markdown](https://python-markdown.github.io/)：

```bash
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install markdown
python tools/build_site.py .
```

生成 `docs/`：首页、12 个章页、译名表、底本说明、三要两段、全帙与站点地图。

### EPUB

`tools/build_book.sh` 先归一标题层级，再合并各章并调用 pandoc 生成 `dist/摩奴法论.epub`。

## 版权

梵文原典为公有领域文献。中文译文、校注、新增术语及本仓库的构建代码，著作权归译者与项目作者所有。底本电子本的许可见 `sources.md`。
