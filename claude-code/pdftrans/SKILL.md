---
name: pdftrans
description: "将 PDF 中的文本在原位置替换为另一种语言（不限源语言/目标语言，如英译中、中译英），保留图片、矢量图、表格与版式。适用于 Claude Code 与 opencode（Anthropic Agent Skills 格式，两者通用）。用户要求'翻译 PDF / 把论文翻成另一种语言 / 中文版 PDF / 保留格式翻译 / 不改变图片的翻译'时使用。流程：PyMuPDF 提取结构 → 生成译文数据 → 原位涂抹+重绘，内置 LaTeX Type1 小字号字体保护（全量重绘）与验证。若只是提取文字、转 docx、或做讲解稿/总结（无 PDF 翻译需求），不要使用本 skill。"
---

# PDF 翻译（保留图片与版式）

> 本 skill 为 Anthropic Agent Skills 格式，**Claude Code 与 opencode 通用**。
> 安装：Claude Code → `~/.claude/skills/pdftrans/`；opencode → `~/.config/opencode/skill/pdftrans/`（或项目 `.opencode/skill/pdftrans/`）。

把 PDF 中的文本**原位替换**为另一种语言（不限源语言/目标语言，如英文→中文），图片/矢量图/表格规则线/版式一律不动。产出与原文同目录的翻译版 PDF（默认 `*_translated.pdf`）。

## 环境检查（先做，别假设）

- `python` + `pymupdf`（旧名 fitz）。缺则 `pip install pymupdf`。
- 中文字体（Windows）：`C:\Windows\Fonts\simsun.ttc`（宋体·正文）、`simhei.ttf`（黑体·标题）。
  其它平台先找可用 CJK 字体（Noto Serif/Sans CJK），再替换脚本里的字体路径。
- 若用户还要 Word/讲解稿：python-docx（生成 .docx 用，正文宋体+黑体标题，eastAsia 字体名必须设）。

## 总流程（5 步）

1. **结构提取**：`python pdftrans.py <in.pdf> --dump` 生成 `_allblocks.json`（dict 模式顺序索引：每页的块 rect/maxsize/text/spans）。
2. **分类文本块**（读 _allblocks.json）：
   - 正文段落 / 章节标题 / 题目 / 摘要 → PARA（整块重排）
   - 表格单元格、图注/表注、子图题注 → SPAN（原位替换）
   - 跨页断开的段落 → 各页片段各翻译一条（自然成句），或 RECT 精确分块
   - **不翻译**：图内标注（矢量图内部文字，如网络结构图里的层名）、页码、arXiv 角标、作者名、参考文献条目、数字/公式
3. **写译文**：按 `translations_template.py` 在同目录生成 `translations.py`（PARA/SPAN/RECT 三个字典）。
4. **重建**：`python pdftrans.py <in.pdf> <out.pdf>`（自动校验键与提取一致性；自动检测需重绘的页）。
5. **验证**：`python verify.py <in.pdf> <out.pdf>` + 渲染若干页 PNG 目检（脚本只能做客观检查）。

## 关键决策与踩坑（省 token 的核心——不要重新踩）

1. **块编号**：必须用 `get_text('dict')` 模式的**顺序索引**；`get_text('blocks')` 的 bno 在有图片/Form XObject 的页会错位。脚本已统一。
2. **redact 会损坏 LaTeX Type1 字体**：对 6pt 左右的 Computer Modern 系字体（CMR6/CMSY6/CMMI6，无 ToUnicode），apply_redactions 会把幸存文本**重编码错位**（如 `3×3/2` 变成 `×3=2`），甚至整行消失。症状：提取缺字符/字形错乱/墨迹异常。对策：该页改用**全量重绘**——涂抹全部文本 → 用 `doc.extract_font` 取原字体（pymupdf.Font 能载入 PFA Type1）→ 逐 span 用 `tw.append` 重绘数字/符号 → 再画中文。脚本自动检测（页含 Type1 字体且有 6pt 左右表格字号文本 5.5<=size<=7.5；4pt 图内标注不触发，实测 redact 对它们安全）或 `--redraw-pages` 指定。
3. **重绘页只重画"未被翻译覆盖"的 span**：脚本收集本页 PARA/SPAN/RECT 覆盖的 (块seq, span序号) 集合，重绘时全部跳过——只重绘保留内容（表格数字/符号、页码等）。被中文替换的题注/正文段**绝不能**重绘，否则英文会复现在译文上方重叠（历史 bug）。
4. **精确定位用 `tw.append`，不用 `fill_textbox`**：fill_textbox 在行高>矩形高的 6pt 单元格会**截断末字符**（如 `112`→`11`）；且返回空列表≠没写入。单字符/短文本单元格一律 `tw.append(origin, text, font, fontsize)`。
5. **origin 偏移要按 (字体, 字符) 标定**：各字体 em 框/基线不同（CMSY6 desc=-0.948，em 框高 10.4pt@6pt），用临时页渲染该字体该字符一次，测 `origin→提取bbox左上` 偏移，再按 span 的 bbox 左上定位。每 (xref, char) 缓存。
6. **符号字体的大 em 框产生提取 bbox 伪影**：CMSY6 的 × 提取框比墨迹高一大截，会与相邻 span 的 bbox "重叠"——那是伪影，不是视觉问题；验证重叠时人工排除。
7. **单元格绘制右边界**：同行下一个 span 的 x0（列边界）；行内最后一个用「块 x1 与同列带 max x1 的较大者」。
8. **段落重排自适应**：以块 maxsize 为初始字号，`fill_textbox(..., warn=False)` 溢出会抛 ValueError → 每次 -0.2pt 缩小，下限 55%；行距 lineheight=1.1（贴合 LaTeX 11pt/10pt）。
9. **涂抹顺序**：一页内先 add_redact_annot 全部矩形（矩形 +(-1,-1,1,1) 是外扩，不是平移），再 apply_redactions 一次，最后统一绘制；`images=PDF_REDACT_IMAGE_NONE, graphics=PDF_REDACT_LINE_ART_NONE` 保图片与矢量图。
10. **封面式"白底覆盖+重绘"是备选**：redact 实在不可用时，用 `page.draw_rect(rect, color=None, fill=(1,1,1))` 盖原文再画中文（fill 纯色无描边，`1 1 1 rg f`），代价是原文残留在文本层（复制会有中英重叠），仅作兜底。
11. **编码与文件名**：中文文件名/控制台乱码是 GBK 控制台显示问题，不是文件问题（用 `python -X utf8` 或读文件验证）；txt 交付物写 UTF-8 带 BOM（首字符 U+FEFF）保记事本兼容；不要动用户的原始 PDF。
12. **别乱删文件**：清理临时文件前先列出保留清单，用户目录里与任务无关的文件一律不碰（历史教训：误删过用户的 zip）。

## 术语与格式约定

- 保留专名：Inception、GoogLeNet、ILSVRC、CNN、R-CNN、Selective Search、multi-box、Dropout、softmax、top-1/top-5、mAP、DistBelief 等。
- 常用译法：卷积神经网络、最大池化、平均池化、整流线性激活（ReLU）、降维、滤波器、全连接层、边界框、区域建议、过拟合、学习率、随机梯度下降、集成、赫布原则、参考文献（条目本身保留英文）。
- 图注「Figure N: ...」→「图 N：...」；表注「Table N: ...」→「表 N：...」；子图 (a)(b) 保留前缀。
- 章节标题「1 Introduction」→「1 引言」单行替换（块文本里的 \n 是提取伪影，替换为空格）。

## 脚本（按需读取，不预加载）

- `scripts/pdftrans.py` — 重建主脚本（dump / 自动重绘 / 校验 / 绘制）
- `scripts/translations_template.py` — 译文数据模板
- `scripts/verify.py` — 验证脚本（图片/数字/重叠/墨迹/残留英文）

## 完成后

- 报告输出文件路径、图片与图内标注保留情况、哪些页用了重绘保护、验证结果。
- 若用户还要配套材料（讲解稿/知识点总结），讲解稿要能"对着论文顺着读"（按页码分节），总结做成 Word。
