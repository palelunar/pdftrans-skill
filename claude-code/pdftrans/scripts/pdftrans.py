#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pdftrans.py — PDF 原位翻译重建脚本（保留图片、矢量图与版式）

用法:
  python pdftrans.py <input.pdf> <output.pdf>
  python pdftrans.py <input.pdf> --dump                 # 仅导出结构参考 _allblocks.json
  python pdftrans.py <input.pdf> <output.pdf> --redraw-pages 6,9    # 强制指定页用全量重绘
  python pdftrans.py <input.pdf> <output.pdf> --no-redraw          # 禁用自动重绘

依赖:
  pip install pymupdf
  中文字体（Windows）：C:\\Windows\\Fonts\\simsun.ttc（宋体-正文）、simhei.ttf（黑体-标题）

译文数据:
  同目录 translations.py，含 PARA / SPAN / RECT 三个字典（结构见 translations_template.py）。
  键规则: (页码1起, 块seq) / (页码, 块seq, span序号) / (页码, (x0,y0,x1,y1))。
  seq 是 get_text('dict') 模式按顺序枚举的文本块索引（不是 blocks 模式的 bno！二者在有图页不一致）。

流程: 校验提取一致 -> 逐页处理 -> 绘制中文 -> 保存。
  - 普通页: 涂抹(redact) 原文再绘制中文（文本层干净）。
  - 重绘页(自动检测或 --redraw-pages): 涂抹全部文本 -> 用原字体重绘数字/符号 -> 绘制中文。
    用于 LaTeX Type1 小字号字体（CMR6/CMSY6/CMMI6 等），redact 会把幸存文本重编码损坏。
"""
import sys, re, json, os
import pymupdf

SIMSUN = os.environ.get('PDFTRANS_SIMSUN', r'C:\Windows\Fonts\simsun.ttc')
SIMHEI = os.environ.get('PDFTRANS_SIMHEI', r'C:\Windows\Fonts\simhei.ttf')

LIG = {'\ufb00': 'ff', '\ufb01': 'fi', '\ufb02': 'fl', '\ufb03': 'ffi', '\ufb04': 'ffl'}


def norm(s):
    for k, v in LIG.items():
        s = s.replace(k, v)
    return re.sub(r'\s+', '', s)


def live_blocks(page):
    """dict 模式顺序枚举文本块: rect/maxsize/text/spans"""
    d = page.get_text('dict')
    blocks = []
    for blk in d['blocks']:
        if blk['type'] != 0:
            continue
        spans = []
        for line in blk['lines']:
            for sp in line['spans']:
                spans.append({'s': len(spans), 'rect': [round(v, 2) for v in sp['bbox']],
                              'size': round(sp['size'], 2), 'text': sp['text']})
        if not spans:
            continue
        blocks.append({'rect': [round(v, 2) for v in blk['bbox']],
                       'maxsize': max(s['size'] for s in spans),
                       'text': ''.join(s['text'] for s in spans), 'spans': spans})
    return blocks


def page_needs_redraw(page):
    """页面存在 Type1(pfa/pfb) 字体 且 有 6pt 左右表格字号文本(5.5<=size<=7.5)
    -> redact 会把幸存文本重编码损坏，需全量重绘。
    注意：4pt 图内标注等更小字号不触发（实测 redact 对它们安全）。"""
    fonts = page.get_fonts()
    has_type1 = any(f[1] in ('pfa', 'pfb') or f[2] == 'Type1' for f in fonts)
    if not has_type1:
        return False
    for blk in live_blocks(page):
        for sp in blk['spans']:
            if 5.5 <= sp['size'] <= 7.5:
                return True
    return False


def main():
    args = [a for a in sys.argv[1:]]
    if not args:
        print(__doc__)
        sys.exit(1)
    dump_only = '--dump' in args
    force_pages = None
    if '--redraw-pages' in args:
        i = args.index('--redraw-pages')
        force_pages = {int(x) for x in args[i + 1].split(',')}
        del args[i:i + 2]
    no_redraw = '--no-redraw' in args
    args = [a for a in args if not a.startswith('--')]

    src = args[0]
    out = args[1] if len(args) > 1 else re.sub(r'\.pdf$', '_translated.pdf', src)
    base = os.path.dirname(os.path.abspath(src)) or '.'
    refpath = os.path.join(base, '_allblocks.json')
    sys.path.insert(0, base)
    try:
        import translations as TR
    except ImportError:
        sys.exit('缺少译文数据：请按 scripts/translations_template.py 在 %s 下生成 translations.py' % base)

    doc = pymupdf.open(src)

    # ---- 1) 导出结构参考（编写 translations.py 用）----
    ref = {}
    for pno in range(doc.page_count):
        ref[str(pno)] = live_blocks(doc[pno])
    if dump_only:
        json.dump(ref, open(refpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('dumped:', refpath)
        doc.close()
        return

    # ---- 2) 校验：实时提取与参考一致 ----
    live = {}
    saved = json.load(open(refpath, encoding='utf-8')) if os.path.exists(refpath) else ref
    for pno in range(doc.page_count):
        blocks = live_blocks(doc[pno])
        live[pno + 1] = blocks
        rb = saved[str(pno)]
        if len(blocks) != len(rb):
            sys.exit('page %d: block count mismatch %d vs %d' % (pno + 1, len(blocks), len(rb)))
        for i, (b, r) in enumerate(zip(blocks, rb)):
            if norm(b['text']) != norm(r['text']):
                sys.exit('page %d seq %d text mismatch: %r vs %r' % (pno + 1, i, b['text'][:60], r['text'][:60]))
    print('verify: extraction matches reference')

    for (pno, seq), _ in TR.PARA.items():
        if seq >= len(live[pno]):
            sys.exit('PARA key invalid: page %d seq %d' % (pno, seq))
    for (pno, seq, si), _ in TR.SPAN.items():
        if seq >= len(live[pno]) or si >= len(live[pno][seq]['spans']):
            sys.exit('SPAN key invalid: page %d seq %d si %d' % (pno, seq, si))
    print('verify: translation keys valid')

    # ---- 3) 准备绘制项 ----
    work = {}

    def style_font(st):
        if st == 'title':
            return SIMHEI, 1
        if st == 'heading':
            return SIMHEI, 0
        if st == 'headc':
            return SIMHEI, 1
        return SIMSUN, 0

    for (pno, seq), (style, txt) in TR.PARA.items():
        blk = live[pno][seq]
        ff, align = style_font(style)
        r = pymupdf.Rect(blk['rect'])
        work.setdefault(pno, []).append((r, r, txt, ff, blk['maxsize'], align, False))

    line_groups = {}
    for pno in live:
        groups = {}
        for seq, blk in enumerate(live[pno]):
            for si, sp in enumerate(blk['spans']):
                groups.setdefault((pno, round(sp['rect'][1], 0)), []).append((sp['rect'][0], seq, si))
        line_groups[pno] = groups

    def col_right(pno, x0):
        best = None
        for seq, blk in enumerate(live[pno]):
            for sp in blk['spans']:
                if abs(sp['rect'][0] - x0) <= 10.0:
                    best = sp['rect'][2] if best is None else max(best, sp['rect'][2])
        return best

    for (pno, seq, si), txt in TR.SPAN.items():
        blk = live[pno][seq]
        sp = blk['spans'][si]
        x0, y0, x1, y1 = sp['rect']
        right = None
        for (ox, _, _) in line_groups[pno].get((pno, round(y0, 0)), []):
            if ox > x0 + 3:
                right = ox
                break
        if right is None:
            cb = col_right(pno, x0)
            right = max(blk['rect'][2], cb if cb is not None else blk['rect'][2])
        work.setdefault(pno, []).append((pymupdf.Rect(x0, y0, x1, y1),
                                         pymupdf.Rect(x0, y0, max(right, x1), y1),
                                         txt, SIMSUN, sp['size'], 0, True))

    for (pno, (x0, y0, x1, y1)), (style, txt) in TR.RECT.items():
        ff, align = style_font(style)
        r = pymupdf.Rect(x0, y0, x1, y1)
        work.setdefault(pno, []).append((r, r, txt, ff, 10.0, align, False))

    # ---- 4) 绘制中文 ----
    def draw_items(page, items):
        for cover, draw, txt, ff, base, align, one_line in items:
            font = pymupdf.Font(fontfile=ff)
            size = base
            min_size = max(3.0, base * 0.55)
            placed = False
            while size >= min_size - 1e-9:
                if one_line and font.text_length(txt, fontsize=size) > draw.width + 1.5:
                    size = round(size - 0.2, 2)
                    continue
                tw = pymupdf.TextWriter(page.rect)
                try:
                    tw.fill_textbox(draw, txt, font=font, fontsize=size, lineheight=1.1,
                                    align=align, warn=False)  # warn=False 溢出会抛 ValueError
                    tw.write_text(page, color=(0, 0, 0))
                    placed = True
                    break
                except ValueError:
                    size = round(size - 0.2, 2)
            if not placed:
                tw = pymupdf.TextWriter(page.rect)
                tw.fill_textbox(draw, txt, font=font, fontsize=min_size, lineheight=1.1,
                                align=align, warn='none')
                tw.write_text(page, color=(0, 0, 0))
                print('WARN page %d fallback min-size: %r' % (page.number + 1, txt[:20]))

    # ---- 5) 逐页处理 ----
    redraw_pages = set()
    if no_redraw:
        redraw_pages = set()
    elif force_pages is not None:
        redraw_pages = force_pages
    else:
        redraw_pages = {p + 1 for p in range(doc.page_count) if page_needs_redraw(doc[p])}
    if redraw_pages:
        print('redraw pages (Type1 small-font protection):', sorted(redraw_pages))

    for pno, items in work.items():
        page = doc[pno - 1]
        if pno in redraw_pages:
            # ---- 全量重绘：涂抹全部文本 -> 原字体重绘数字/符号 -> 绘制中文 ----
            d = page.get_text('dict')
            font_by_xref = {}
            for f in page.get_fonts():
                try:
                    _, _, _, content = doc.extract_font(f[0])
                    font_by_xref[f[0]] = pymupdf.Font(fontbuffer=content)
                except Exception:
                    pass
            xref_by_name = {f[3].split('+')[-1]: f[0] for f in page.get_fonts()}
            spans_all = []
            for blk in d['blocks']:
                if blk['type'] != 0:
                    continue
                seq = blk['number']
                si = 0
                for line in blk['lines']:
                    for sp in line['spans']:
                        spans_all.append({'seq': seq, 's': si, 'text': sp['text'],
                                          'rect': [round(v, 2) for v in sp['bbox']],
                                          'size': round(sp['size'], 2),
                                          'xref': xref_by_name.get(sp['font'].split('+')[-1])})
                        si += 1
            for b in live[pno]:
                page.add_redact_annot(pymupdf.Rect(b['rect']) + (-1, -1, 1, 1))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                                  graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                  text=pymupdf.PDF_REDACT_TEXT_REMOVE)
            ink_off = {}

            def measure(xref, ch):
                key = (xref, ch)
                if key in ink_off:
                    return ink_off[key]
                font = font_by_xref[xref]
                td = pymupdf.open()
                tp = td.new_page(width=200, height=200)
                tw = pymupdf.TextWriter(tp.rect)
                tw.append((10, 100), ch, font=font, fontsize=6)
                tw.write_text(tp, color=(0, 0, 0))
                bbox = None
                for blk in tp.get_text('dict')['blocks']:
                    if blk['type'] != 0:
                        continue
                    for line in blk['lines']:
                        for sp in line['spans']:
                            if sp['text'] == ch:
                                bbox = sp['bbox']
                td.close()
                ink_off[key] = (10 - bbox[0], 100 - bbox[1]) if bbox else (0, 0)
                return ink_off[key]

            # 本页被中文翻译覆盖的 span：(块seq, span序号) 集合 —— 这些绝不能重绘
            covered = set()
            for (pg, seq, si), _ in TR.SPAN.items():
                if pg == pno:
                    covered.add((seq, si))
            for (pg, seq), _ in TR.PARA.items():
                if pg == pno:
                    for sp in spans_all:
                        if sp['seq'] == seq:
                            covered.add((sp['seq'], sp['s']))
            for (pg, (x0, y0, x1, y1)), _ in TR.RECT.items():
                if pg == pno:
                    rc = pymupdf.Rect(x0, y0, x1, y1)
                    for sp in spans_all:
                        if rc.contains(pymupdf.Rect(sp['rect']).center):
                            covered.add((sp['seq'], sp['s']))
            for sp in spans_all:
                if (sp['seq'], sp['s']) in covered:
                    continue
                font = font_by_xref.get(sp['xref'])
                if font is None:
                    continue
                ox, oy = measure(sp['xref'], sp['text'][0])
                r = pymupdf.Rect(sp['rect'])
                tw = pymupdf.TextWriter(page.rect)
                tw.append((r.x0 + ox, r.y0 + oy), sp['text'], font=font, fontsize=sp['size'])
                tw.write_text(page, color=(0, 0, 0))
            draw_items(page, items)
            print('page %d (redraw): %d items' % (pno, len(items)))
        else:
            for cover, draw, txt, ff, base, align, one_line in items:
                page.add_redact_annot(cover + (-1, -1, 1, 1))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                                  graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                  text=pymupdf.PDF_REDACT_TEXT_REMOVE)
            draw_items(page, items)
            print('page %d: %d items' % (pno, len(items)))

    doc.save(out, garbage=3, deflate=True)
    print('saved:', out)
    doc.close()


if __name__ == '__main__':
    main()
