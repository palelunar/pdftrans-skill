# -*- coding: utf-8 -*-
"""
译文数据说明 — 推荐使用 JSONL 行式格式（弱模型不易写崩、可按页拆分、断点续翻）。

■ 推荐：JSONL（每行一条 JSON，写错一行不影响其他行）

  位置（可混用，脚本自动合并，后者覆盖前者并 WARN）：
    plan.jsonl                —— `--plan` 自动生成，逐行填 "dst" 即可
    translations.jsonl        —— 单文件手写
    translations/*.jsonl      —— 按页/批次拆分，如 translations/p003.jsonl

  三种条目：
    {"p":1,"b":20,"type":"PARA","style":"body","src":"We propose...","dst":"我们提出……"}
    {"p":3,"b":2,"s":0,"type":"SPAN","dst":"图 1："}
    {"p":9,"type":"RECT","rect":[143.9,392.4,504.0,459.5],"style":"body","dst":"……"}

  字段：
    p     页码（1 起）          b  块seq        s  span序号（SPAN 必填）
    type  PARA 段落重排 / SPAN 原位替换 / RECT 自定义矩形
    style body 正文宋体 / heading 标题黑体 / headc 居中标题 / title 题目黑体居中
    src   原文（仅供参考，可删）  dst 译文（留空=不翻译该行）
    rect  [x0,y0,x1,y1]（RECT 必填，坐标来自 _digest.txt / --show）

■ 兼容：旧格式 translations.py（本文件所示结构），存在时自动合并。

键规则（页码 1 起；块 seq / span 序号来自 get_text('dict') 跳过图片块的顺序枚举，
`--dump` 的 _digest.txt 与 `--plan` 的 plan.jsonl 里都已给好，照抄即可）：

  PARA : (页码, 块seq) -> (style, 译文)          # 段落级重排（正文/标题/整块）
  SPAN : (页码, 块seq, span序号) -> 译文          # 单元格/图注级原位替换
  RECT : (页码, (x0,y0,x1,y1)) -> (style, 译文)  # 自定义矩形（跨页段落分块等）

编写要点：
  - 只列"需要替换"的块/span；数字、页码、图内标注、参考文献条目等不列即保持原样。
  - 跨页断开的段落：把每页的片段当独立条目翻译（自然成句即可）。
  - 图内标注（矢量图内部文字）不要翻译——会改变图片。
  - 表格单元格：SPAN 键用 (页码, 行块seq, span序号)，通常类型列是 span 0。
"""

PARA = {
    # (1, 0): ('title', '深入卷积'),
    # (1, 19): ('headc', '摘要'),
    # (1, 20): ('body', '我们提出了一种……'),
    # (1, 21): ('heading', '1 引言'),
}

SPAN = {
    # 图注：先替换前缀再替换正文，保持居中
    # (3, 2, 0): '图 1：',
    # (3, 2, 2): '来自 ILSVRC 2014 分类挑战赛 1000 个类别中的两个不同类别。',
    # 表格表头/单元格
    # (6, 0, 0): '类型',
    # (6, 6, 0): '卷积',
}

RECT = {
    # (9, (143.9, 392.4, 504.0, 459.5)): ('body', '正方形缩放为 224×224……'),
}
