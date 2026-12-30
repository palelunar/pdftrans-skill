---
name: pdftrans
license: MITNC-1.0 (see LICENSE)
description: "将 PDF 中的文本在原位置替换为另一种语言（不限源语言/目标语言，如英译中、中译英），保留图片、矢量图、表格与版式。适用于 Claude Code 与 opencode（Anthropic Agent Skills 格式，两者通用）。用户要求'翻译 PDF / 把论文翻成另一种语言 / 中文版 PDF / 保留格式翻译 / 不改变图片的翻译'时使用。流程：--dump 提取结构 → --plan 自动分类 → 逐行填译文(JSONL) → 原位涂抹+重绘，内置 LaTeX Type1 小字号字体保护（全量重绘）与验证。若只是提取文字、转 docx、或做讲解稿/总结（无 PDF 翻译需求），不要使用本 skill。"
---

# PDF 翻译（保留图片与版式）

> 本 skill 使用 Open Agent Skills 目录格式，**Codex、Claude Code 与 opencode 通用**。
> 安装：Codex → `~/.agents/skills/pdftrans/`；Claude Code → `~/.claude/skills/pdftrans/`；opencode → `~/.config/opencode/skill/pdftrans/`（或项目 `.opencode/skill/pdftrans/`）。

把 PDF 中的文本**原位替换**为另一种语言（不限源语言/目标语言，如英文→中文），图片/矢量图/表格规则线/版式一律不动。产出与原文同目录的翻译版 PDF（默认 `*_translated.pdf`）。

## 环境检查（先做，别假设）

- `python` + `pymupdf`（旧名 fitz）。缺则 `pip install pymupdf`。
- 中文字体（Windows）：`C:\Windows\Fonts\simsun.ttc`（宋体·正文）、`simhei.ttf`（黑体·标题）。
  其它平台先找可用 CJK 字体（Noto Serif/Sans CJK），用环境变量 `PDFTRANS_SIMSUN` / `PDFTRANS_SIMHEI` 指定。
- 若用户还要 Word/讲解稿：python-docx（生成 .docx 用，正文宋体+黑体标题，eastAsia 字体名必须设）。

## 总流程（6 步）

在 **PDF 所在目录**下工作；全程不要动用户的原始 PDF。

1. **结构导出**：`python pdftrans.py <in.pdf> --dump` → `_digest.txt`（每块一行摘要：页/块seq/字号/span数/预览，**读它做决策，不要读 _allblocks.json**）。
2. **自动分类**：`python pdftrans.py <in.pdf> --plan` → `plan.jsonl`（每行一条待译项：键 + 建议 type/style + 原文 src）+ `_skipped.txt`（被自动跳过的块及理由）。
3. **审查分类**（快速过一遍）：误分类就改该行的 `type`/`style` 或删行；漏译的在 `_skipped.txt` 里，照格式补一行进 plan.jsonl。拿不准某块内容用 `python pdftrans.py <in.pdf> --show <页码> <块seq>` 看全文。
4. **翻译**：逐行把译文填进该行的 `"dst"` 字段。**分批进行（每批 3~5 页）**，context 快满时把已完成的页剪到 `translations/p001.jsonl` 等分页文件（脚本自动合并 `plan.jsonl` / `translations.jsonl` / `translations/*.jsonl`，后者覆盖前者并提示）。
5. **重建**：`python pdftrans.py <in.pdf> <out.pdf>`（自动校验键合法性；自动检测需重绘的页）。
6. **验证**：`python verify.py <in.pdf> <out.pdf>`（stdout 只有摘要，明细在 `_verify_report.txt`；分批期可用 `--pages 3-5` 只查当批页）+ 渲染若干页 PNG 目检（脚本只能做客观检查）。

## 译文条目格式（JSONL，每行一条 JSON）

```jsonl
{"p":1,"b":20,"type":"PARA","style":"body","src":"We propose...","dst":"我们提出……"}
{"p":3,"b":2,"s":0,"type":"SPAN","dst":"图 1："}
{"p":9,"type":"RECT","rect":[143.9,392.4,504.0,459.5],"style":"body","dst":"……"}
```

- `p`=页码(1起)，`b`=块seq，`s`=span序号——plan.jsonl / _digest.txt 里已给好，**照抄，不要自己数**。
- `type`：PARA 段落整块重排 / SPAN 原位替换（表格单元格、图注）/ RECT 自定义矩形（跨页段落分块）。
- `style`：body 正文宋体左对齐 / heading 标题黑体 / headc 居中标题（如「摘要」）/ title 论文题目黑体居中。
- `"dst"` 留空或缺省 = 不翻译该行；`src` 仅供参考可删。写错一行只报那一行，改完重跑即可。
- 兼容旧格式 `translations.py`（PARA/SPAN/RECT 字典），存在时自动合并（详见 scripts/translations_template.py）。

## 分类决策树（plan 建议需要人工改时照此判断）

- 整段正文 / 章节标题 / 题目 / 摘要 → **PARA**（整块重排）
- 图注「Figure N: ...」/ 表注「Table N: ...」→ **SPAN**，前缀 span 与正文 span 各一条（保持居中）；子图 (a)(b) 保留前缀
- 表格内文字单元格（类型列等）→ **SPAN**；纯数字单元格不译
- 跨页断开的段落 → 各页片段各一条 PARA（自然成句），或 RECT 精确分块
- **不翻译**：图内标注（矢量图内部文字，如网络结构图里的层名）、页码、arXiv/DOI 角标、作者名、参考文献条目、数字/公式

## 报错对照表（先查表，不要乱改）

| 报错/告警 | 原因 | 修法 |
|---|---|---|
| `ERROR: ... 第 N 行 JSON 语法错误` | 该行少逗号/引号 | 只改那一行，其他行不受影响 |
| `ERROR: PARA/SPAN 键 (pX,bY,...) 无效` | 页/块/span 号超范围 | `--show X Y` 核对；或原 PDF 换过 → 重新 `--dump` + `--plan` |
| `ERROR: 块数与 _allblocks.json 不一致` / `缺第 N 页数据` | json 是旧文件或别的 PDF 留下的 | 重新 `--dump` + `--plan`，译文条目键要对应重查 |
| `ERROR: 没有任何译文` | 所有行 dst 都是空 | 先填 dst 再重建 |
| `WARN 重复键` | 同一键出现在多个文件 | 后者覆盖前者；删掉多余的那份 |
| `WARN 字体无法提取/保留 span 未能重绘` | 重绘页用了未嵌入字体 | 目检该页保留文本是否完整；缺失严重时考虑 `--no-redraw` |
| `WARN fallback min-size` | 译文太长放不下 | 缩短该条译文 |

## 关键决策与踩坑（省 token 的核心——不要重新踩）

1. **块编号**：必须用 `get_text('dict')` 模式跳过图片块的**顺序索引**；`get_text('blocks')` 的 bno 和 dict 模式的 `number` 在有图片的页都会把图片块算进去而错位。脚本内外已统一（提取、校验、重绘三套共用一套枚举）。
2. **redact 会损坏 LaTeX Type1 字体**：对 6pt 左右的 Computer Modern 系字体（CMR6/CMSY6/CMMI6，无 ToUnicode），apply_redactions 会把幸存文本**重编码错位**（如 `3×3/2` 变成 `×3=2`），甚至整行消失。对策：该页改用**全量重绘**——涂抹全部文本 → 用 `doc.extract_font` 取原字体 → 逐 span 用 `tw.append` 重绘数字/符号 → 再画中文。脚本自动检测（页含 Type1 字体且有 5.5<=size<=7.5 文本；4pt 图内标注不触发）或 `--redraw-pages` 指定。
3. **重绘页只重画"未被翻译覆盖"的 span**：被中文替换的题注/正文段**绝不能**重绘，否则英文会复现在译文上方重叠（历史 bug）。脚本按 (块seq, span序号) 集合跳过。
4. **精确定位用 `tw.append`，不用 `fill_textbox`**：fill_textbox 在行高>矩形高的 6pt 单元格会**截断末字符**（如 `112`→`11`）；且返回空列表≠没写入。单字符/短文本单元格一律 `tw.append(origin, text, font, fontsize)`。
5. **origin 偏移要按 (字体, 字符, 字号) 标定**：各字体 em 框/基线不同（CMSY6 desc=-0.948），用临时页渲染该字体该字符一次，测 `origin→提取bbox左上` 偏移，再按 span 的 bbox 左上定位。
6. **符号字体的大 em 框产生提取 bbox 伪影**：CMSY6 的 × 提取框比墨迹高一大截，会与相邻 span 的 bbox "重叠"——那是伪影，不是视觉问题；验证重叠时人工排除。
7. **`fill_textbox` 的 warn 参数反直觉**（pymupdf 1.28 实测）：`warn=False` 溢出**抛 ValueError**（用于段落自适应缩字号循环）；`warn=True` 只打印警告不抛错（用于兜底）。别按字面意思改。
8. **段落重排自适应**：以块 maxsize 为初始字号，溢出每次 -0.2pt 缩小，下限 55%；行距 lineheight=1.1（贴合 LaTeX 11pt/10pt）。
9. **涂抹顺序**：一页内先 add_redact_annot 全部矩形（矩形 +(-1,-1,1,1) 是外扩，不是平移），再 apply_redactions 一次，最后统一绘制；`images=PDF_REDACT_IMAGE_NONE, graphics=PDF_REDACT_LINE_ART_NONE` 保图片与矢量图。
10. **封面式"白底覆盖+重绘"是备选**：redact 实在不可用时，用 `page.draw_rect(rect, color=None, fill=(1,1,1))` 盖原文再画中文，代价是原文残留在文本层，仅作兜底。
11. **编码与文件名**：中文文件名/控制台乱码是 GBK 控制台显示问题，不是文件问题（用 `python -X utf8` 或读文件验证）；写文件用 UTF-8（读 JSONL 已兼容带 BOM）；不要动用户的原始 PDF。
12. **别乱删文件**：清理临时文件前先列出保留清单，用户目录里与任务无关的文件一律不碰（历史教训：误删过用户的 zip）。
13. **plan 的分类是启发式**：双线栏/海报/幻灯片等非论文版式误分率会升高——第 3 步审查不可省；`_skipped.txt` 里被跳过的块也要扫一眼。

## 术语与格式约定

- 保留专名：Inception、GoogLeNet、ILSVRC、CNN、R-CNN、Selective Search、multi-box、Dropout、softmax、top-1/top-5、mAP、DistBelief 等。
- 常用译法：卷积神经网络、最大池化、平均池化、整流线性激活（ReLU）、降维、滤波器、全连接层、边界框、区域建议、过拟合、学习率、随机梯度下降、集成、赫布原则、参考文献（条目本身保留英文）。
- 图注「Figure N: ...」→「图 N：...」；表注「Table N: ...」→「表 N：...」；子图 (a)(b) 保留前缀。
- 章节标题「1 Introduction」→「1 引言」单行替换（块文本里的 \n 是提取伪影，替换为空格）。

## 脚本（按需读取，不预加载）

- `scripts/pdftrans.py` — 主脚本（--dump / --plan / --show / 重建 / 自动重绘 / 校验）
- `scripts/translations_template.py` — 译文数据格式说明（JSONL 为主，旧格式兼容）
- `scripts/verify.py` — 验证脚本（图片/数字/重叠/墨迹/残留英文；支持 --pages）

## 完成后

- 报告输出文件路径、图片与图内标注保留情况、哪些页用了重绘保护、验证结果。
- 若用户还要配套材料（讲解稿/知识点总结），讲解稿要能"对着论文顺着读"（按页码分节），总结做成 Word。
