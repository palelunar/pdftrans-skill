#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pdftrans.py — PDF 原位翻译重建脚本（保留图片、矢量图与版式）

用法:
  python pdftrans.py <in.pdf> --dump                    # 导出 _digest.txt(摘要) + _allblocks.json(校验用)
  python pdftrans.py <in.pdf> --plan                    # 自动分类生成 plan.jsonl，逐行填 "dst" 即完成翻译
  python pdftrans.py <in.pdf> --show <页码> <块seq>      # 查看指定块全文与 span 明细
  python pdftrans.py <in.pdf> [out.pdf]                 # 重建翻译版 PDF（默认 *_translated.pdf）
  附加: --redraw-pages 6,9  强制指定页全量重绘 | --no-redraw  禁用自动重绘

译文数据（JSONL，每行一条 JSON；多来源自动合并，后者覆盖前者并 WARN）:
  plan.jsonl / translations.jsonl / translations/*.jsonl（可按页拆分，如 translations/p003.jsonl）
    {"p":1,"b":20,"type":"PARA","style":"body","src":"原文(可省)","dst":"译文"}
    {"p":3,"b":2,"s":0,"type":"SPAN","dst":"图 1："}
    {"p":9,"type":"RECT","rect":[x0,y0,x1,y1],"style":"body","dst":"译文"}
  兼容旧格式 translations.py（PARA/SPAN/RECT 字典）。

键规则: 页码 1 起；块seq/span序号是 get_text('dict') 跳过图片块后的顺序枚举
（plan.jsonl 与 _digest.txt 里已给好，照抄即可；不要用 blocks 模式的 bno）。
"""
import sys, re, json, os, glob
import pymupdf

SIMSUN = os.environ.get('PDFTRANS_SIMSUN', r'C:\Windows\Fonts\simsun.ttc')
SIMHEI = os.environ.get('PDFTRANS_SIMHEI', r'C:\Windows\Fonts\simhei.ttf')

LIG = {'ﬀ': 'ff', 'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬃ': 'ffi', 'ﬄ': 'ffl'}
VALID_STYLES = ('body', 'heading', 'headc', 'title')


def die(msg):
    sys.exit('ERROR: ' + msg)


def norm(s):
    for k, v in LIG.items():
        s = s.replace(k, v)
    return re.sub(r'\s+', '', s)


def live_blocks(page):
    """dict 模式顺序枚举文本块（跳过图片块）: rect/maxsize/text/spans"""
    d = page.get_text('dict')
    blocks = []
    for blk in d['blocks']:
        if blk['type'] != 0:
            continue
        spans = []
        line_texts = []
        for line in blk['lines']:
            lt = []
            for sp in line['spans']:
                spans.append({'s': len(spans), 'rect': [round(v, 2) for v in sp['bbox']],
                              'size': round(sp['size'], 2), 'text': sp['text']})
                lt.append(sp['text'])
            line_texts.append(''.join(lt))
        if not spans:
            continue
        blocks.append({'rect': [round(v, 2) for v in blk['bbox']],
                       'maxsize': max(s['size'] for s in spans),
                       'text': '\n'.join(line_texts), 'spans': spans})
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


# ---------------- --plan 自动分类 ----------------

CAPTION_RE = re.compile(r'^\s*(figure|fig\.?|table|algorithm)\s*\d+', re.I)
LINK_RE = re.compile(r'(arxiv:|doi\b|https?://|www\.)', re.I)
NUMONLY_RE = re.compile(r"^[\d\s×x/\.,KMB%\-\(\)#:'’]+$")
REF_HEAD_RE = re.compile(r'^\s*(references|bibliography|参考文献)\s*\.?\s*$', re.I)


def write_plan(doc, all_blocks, planpath, skippath):
    sizes = sorted(sp['size'] for blocks in all_blocks for b in blocks for sp in b['spans'])
    body = sizes[len(sizes) // 2] if sizes else 10.0
    lines = [{'meta': 1, 'pages': doc.page_count, 'body_size': body,
              'how': '逐行把 dst 填上译文即完成翻译；不译的行删除或留空 dst；type/style 可按需改；漏译的块见 _skipped.txt 并照格式补行'}]
    skipped = []
    refs = False
    for p in range(doc.page_count):
        ph = doc[p].rect.height
        for seq, b in enumerate(all_blocks[p]):
            text = re.sub(r'\s+', ' ', b['text']).strip()
            if not text:
                continue
            y0, y1 = b['rect'][1], b['rect'][3]
            if REF_HEAD_RE.match(text):
                refs = True
                lines.append({'p': p + 1, 'b': seq, 'type': 'PARA', 'style': 'heading', 'src': text, 'dst': ''})
                continue
            if refs:
                skipped.append((p + 1, seq, '参考文献条目', text[:40]))
                continue
            if text.isdigit() and len(text) <= 4 and (y1 < 70 or y0 > ph - 70):
                skipped.append((p + 1, seq, '页码', text[:40]))
                continue
            if NUMONLY_RE.match(text) and len(text) <= 12:
                skipped.append((p + 1, seq, '纯数字/符号', text[:40]))
                continue
            if LINK_RE.search(text) and len(text) <= 100:
                skipped.append((p + 1, seq, 'arXiv/DOI/链接', text[:40]))
                continue
            if CAPTION_RE.match(text):
                for sp in b['spans']:
                    st = re.sub(r'\s+', ' ', sp['text']).strip()
                    if st:
                        lines.append({'p': p + 1, 'b': seq, 's': sp['s'], 'type': 'SPAN', 'src': st, 'dst': ''})
                continue
            # 表格状：同一行(视觉行)有 >=3 个 span 且中位长度短 → 逐 span 原位替换（纯数字 span 不译）
            spans_txt = [re.sub(r'\s+', ' ', sp['text']).strip() for sp in b['spans']]
            nsp = len(spans_txt)
            ys = [round(sp['rect'][1]) for sp in b['spans']]
            same_line_max = max((ys.count(y) for y in set(ys)), default=0)
            if nsp >= 3 and same_line_max >= 3 and sorted(len(t) for t in spans_txt)[nsp // 2] <= 12:
                added = False
                for sp, st in zip(b['spans'], spans_txt):
                    if st and not NUMONLY_RE.match(st):
                        lines.append({'p': p + 1, 'b': seq, 's': sp['s'], 'type': 'SPAN', 'src': st, 'dst': ''})
                        added = True
                if not added:
                    skipped.append((p + 1, seq, '表格数字', text[:40]))
                continue
            style = 'body'
            if b['maxsize'] >= body * 1.2 and len(text) <= 90:
                style = 'heading'
            if text.strip().lower() == 'abstract':
                style = 'headc'
            if p == 0 and b['maxsize'] >= body * 1.5 and len(text) <= 120:
                style = 'title'
            lines.append({'p': p + 1, 'b': seq, 'type': 'PARA', 'style': style, 'src': text, 'dst': ''})
    with open(planpath, 'w', encoding='utf-8') as f:
        for ln in lines:
            f.write(json.dumps(ln, ensure_ascii=False) + '\n')
    with open(skippath, 'w', encoding='utf-8') as f:
        f.write('# 自动跳过的块（如需翻译，照 plan.jsonl 格式补一行即可）\n')
        for pg, seq, reason, prev in skipped:
            f.write('p%d b%d [%s] %s\n' % (pg, seq, reason, prev))
    print('plan: %s（待译 %d 条；自动跳过 %d 块见 _skipped.txt）'
          % (planpath, len(lines) - 1, len(skipped)))


# ---------------- 译文加载（JSONL 多来源 + 旧版 translations.py） ----------------

def load_translations(base):
    PARA, SPAN, RECT = {}, {}, {}

    def put(kind, key, val, srcname):
        tgt = {'PARA': PARA, 'SPAN': SPAN, 'RECT': RECT}[kind]
        if key in tgt:
            print('WARN 重复键 %s%r（%s 覆盖先前值）' % (kind, key, srcname))
        tgt[key] = val

    pyfile = os.path.join(base, 'translations.py')
    if os.path.exists(pyfile):
        sys.path.insert(0, base)
        try:
            import translations as TR
            for k, v in TR.PARA.items():
                put('PARA', tuple(k), v, 'translations.py')
            for k, v in TR.SPAN.items():
                put('SPAN', tuple(k), v, 'translations.py')
            for k, v in TR.RECT.items():
                put('RECT', (k[0], tuple(k[1])), v, 'translations.py')
            print('loaded: translations.py（旧格式，建议迁移到 translations.jsonl）')
        except SystemExit:
            raise
        except Exception as e:
            die('translations.py 读取失败: %s（检查语法/缩进；建议改用 JSONL 行式格式，一行一错不影响全局）' % e)

    files = []
    for name in ('plan.jsonl', 'translations.jsonl'):
        fp = os.path.join(base, name)
        if os.path.exists(fp):
            files.append(fp)
    tdir = os.path.join(base, 'translations')
    if os.path.isdir(tdir):
        files.extend(sorted(glob.glob(os.path.join(tdir, '*.jsonl'))))
    for fp in files:
        fn = os.path.basename(fp)
        with open(fp, encoding='utf-8-sig') as f:
            for ln, raw in enumerate(f, 1):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    rec = json.loads(raw)
                except json.JSONDecodeError as e:
                    die('%s 第 %d 行 JSON 语法错误: %s（只改这一行即可）\n  内容: %s'
                        % (fn, ln, e, raw[:60]))
                if rec.get('meta'):
                    continue
                dst = rec.get('dst')
                if not dst:
                    continue
                where = '%s 第 %d 行' % (fn, ln)
                try:
                    p = int(rec['p'])
                except (KeyError, TypeError, ValueError):
                    die('%s 缺少有效 "p"(页码) 字段: %s' % (where, raw[:60]))
                typ = rec.get('type') or ('SPAN' if 's' in rec else 'PARA')
                style = rec.get('style', 'body')
                if typ in ('PARA', 'RECT') and style not in VALID_STYLES:
                    die('%s style %r 无效（可选: %s）' % (where, style, '/'.join(VALID_STYLES)))
                try:
                    if typ == 'PARA':
                        put('PARA', (p, int(rec['b'])), (style, dst), where)
                    elif typ == 'SPAN':
                        put('SPAN', (p, int(rec['b']), int(rec['s'])), dst, where)
                    elif typ == 'RECT':
                        r = rec.get('rect')
                        if not (isinstance(r, list) and len(r) == 4):
                            die('%s RECT 条目缺 "rect":[x0,y0,x1,y1]' % where)
                        put('RECT', (p, tuple(float(v) for v in r)), (style, dst), where)
                    else:
                        die('%s type %r 未知（应为 PARA/SPAN/RECT）' % (where, typ))
                except (KeyError, TypeError, ValueError) as e:
                    die('%s 字段缺失或类型错误: %s（PARA 需 p/b；SPAN 需 p/b/s）' % (where, e))
    return PARA, SPAN, RECT


# ---------------- 主流程 ----------------

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    dump_only = '--dump' in args
    plan_mode = '--plan' in args
    no_redraw = '--no-redraw' in args
    show = None
    if '--show' in args:
        i = args.index('--show')
        try:
            show = (int(args[i + 1]), int(args[i + 2]))
        except (IndexError, ValueError):
            die('--show 用法: --show <页码> <块seq>，例如 --show 3 2')
        del args[i:i + 3]
    force_pages = None
    if '--redraw-pages' in args:
        i = args.index('--redraw-pages')
        try:
            force_pages = {int(x) for x in args[i + 1].split(',')}
        except (IndexError, ValueError):
            die('--redraw-pages 用法: --redraw-pages 6,9（页码逗号分隔）')
        del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if not args:
        die('缺少输入 PDF 路径')
    src = args[0]
    if not os.path.exists(src):
        die('找不到输入文件: %s' % src)
    base = os.path.dirname(os.path.abspath(src)) or '.'
    refpath = os.path.join(base, '_allblocks.json')

    doc = pymupdf.open(src)
    all_blocks = [live_blocks(doc[p]) for p in range(doc.page_count)]

    # ---- --dump：导出结构参考（此时还没有任何译文文件，必须最先可用）----
    if dump_only:
        ref = {str(p): all_blocks[p] for p in range(doc.page_count)}
        with open(refpath, 'w', encoding='utf-8') as f:
            json.dump(ref, f, ensure_ascii=False, separators=(',', ':'))
        digestpath = os.path.join(base, '_digest.txt')
        n = 0
        with open(digestpath, 'w', encoding='utf-8') as f:
            f.write('# 每行: p页码 b块seq sz最大字号 n span数 | 预览(前80字符)。看全文: --show <页码> <块seq>\n')
            for p in range(doc.page_count):
                for seq, b in enumerate(all_blocks[p]):
                    preview = re.sub(r'\s+', ' ', b['text']).strip()[:80]
                    f.write('p%d b%d sz%.1f n%d | %s\n' % (p + 1, seq, b['maxsize'], len(b['spans']), preview))
                    n += 1
        print('dumped: %s（%d 页 %d 块）' % (refpath, doc.page_count, n))
        print('digest: %s' % digestpath)
        doc.close()
        return

    # ---- --plan：自动分类生成 plan.jsonl ----
    if plan_mode:
        write_plan(doc, all_blocks, os.path.join(base, 'plan.jsonl'), os.path.join(base, '_skipped.txt'))
        doc.close()
        return

    # ---- --show：查看单块全文 ----
    if show:
        pno, seq = show
        if not (1 <= pno <= doc.page_count):
            die('页码 %d 超出范围（本文档共 %d 页）' % (pno, doc.page_count))
        blocks = all_blocks[pno - 1]
        if not (0 <= seq < len(blocks)):
            die('块 seq %d 超出范围（第 %d 页共 %d 个文本块，seq 0~%d；见 _digest.txt）'
                % (seq, pno, len(blocks), len(blocks) - 1))
        b = blocks[seq]
        print('p%d b%d rect=%s maxsize=%.2f' % (pno, seq, b['rect'], b['maxsize']))
        for sp in b['spans']:
            print('  s%d sz%.2f rect=%s | %s' % (sp['s'], sp['size'], sp['rect'], sp['text']))
        print('--- 整块文本 ---')
        print(b['text'])
        doc.close()
        return

    # ---- 重建模式 ----
    if len(args) > 1:
        out = args[1]
    else:
        root, ext = os.path.splitext(src)
        out = root + '_translated.pdf'
    if os.path.abspath(out) == os.path.abspath(src):
        die('输出路径不能与输入相同（会覆盖原始 PDF）')

    # 1) 校验：实时提取与参考一致
    live = {}
    saved = None
    if os.path.exists(refpath):
        try:
            saved = json.load(open(refpath, encoding='utf-8'))
        except json.JSONDecodeError:
            die('_allblocks.json 已损坏，请重新运行: python pdftrans.py <in.pdf> --dump')
    for pno in range(doc.page_count):
        blocks = all_blocks[pno]
        live[pno + 1] = blocks
        if saved is None:
            continue
        rb = saved.get(str(pno))
        if rb is None:
            die('_allblocks.json 缺第 %d 页数据（可能来自其他 PDF），请重新 --dump 和 --plan' % (pno + 1))
        if len(blocks) != len(rb):
            die('第 %d 页块数与 _allblocks.json 不一致（%d vs %d）——原 PDF 可能换过，请重新 --dump 和 --plan'
                % (pno + 1, len(blocks), len(rb)))
        for i, (b, r) in enumerate(zip(blocks, rb)):
            if norm(b['text']) != norm(r['text']):
                die('第 %d 页块 %d 文本与 _allblocks.json 不一致——原 PDF 可能换过，请重新 --dump 和 --plan'
                    % (pno + 1, i))
    print('verify: extraction matches reference' if saved else
          'note: 无 _allblocks.json，跳过一致性校验（建议先 --dump）')

    # 2) 加载译文并校验键
    PARA, SPAN, RECT = load_translations(base)
    if not (PARA or SPAN or RECT):
        die('没有任何译文：请先 --plan 并在 plan.jsonl 逐行填 "dst"，或创建 translations.jsonl（格式见脚本 docstring）')
    for (pno, seq) in PARA:
        if pno not in live:
            die('PARA 键页码 %d 超出范围（共 %d 页）' % (pno, doc.page_count))
        if not (0 <= seq < len(live[pno])):
            die('PARA 键 (p%d,b%d) 无效：第 %d 页只有 %d 个文本块（seq 0~%d）。用 --show %d <seq> 核对'
                % (pno, seq, pno, len(live[pno]), len(live[pno]) - 1, pno))
    for (pno, seq, si) in SPAN:
        if pno not in live or not (0 <= seq < len(live[pno])):
            die('SPAN 键 (p%d,b%d,%d) 无效：页码或块号超范围。用 --show 核对' % (pno, seq, si))
        if not (0 <= si < len(live[pno][seq]['spans'])):
            die('SPAN 键 (p%d,b%d,s%d) 无效：该块只有 %d 个 span（s 0~%d）。用 --show %d %d 核对'
                % (pno, seq, si, len(live[pno][seq]['spans']), len(live[pno][seq]['spans']) - 1, pno, seq))
    for (pno, _) in RECT:
        if pno not in live:
            die('RECT 键页码 %d 超出范围（共 %d 页）' % (pno, doc.page_count))
    print('verify: translation keys valid（PARA %d / SPAN %d / RECT %d）' % (len(PARA), len(SPAN), len(RECT)))

    # 3) 准备绘制项
    work = {}

    def style_font(st):
        if st in ('title', 'headc'):
            return SIMHEI, 1
        if st == 'heading':
            return SIMHEI, 0
        return SIMSUN, 0

    for (pno, seq), (style, txt) in PARA.items():
        blk = live[pno][seq]
        ff, align = style_font(style)
        r = pymupdf.Rect(blk['rect'])
        work.setdefault(pno, []).append((r, r, txt, ff, blk['maxsize'], align, False))

    # 行内右边界：按 (y0,x0) 排序后找 y 容差内最近的右侧 span
    line_index = {}
    for pno in live:
        pts = []
        for seq, blk in enumerate(live[pno]):
            for sp in blk['spans']:
                pts.append((sp['rect'][1], sp['rect'][0]))
        pts.sort()
        line_index[pno] = pts

    def next_right(pno, y0, x0):
        best = None
        for (yy, xx) in line_index[pno]:
            if abs(yy - y0) <= 2.0 and xx > x0 + 3 and (best is None or xx < best):
                best = xx
        return best

    def col_right(pno, x0):
        best = None
        for seq, blk in enumerate(live[pno]):
            for sp in blk['spans']:
                if abs(sp['rect'][0] - x0) <= 10.0:
                    best = sp['rect'][2] if best is None else max(best, sp['rect'][2])
        return best

    for (pno, seq, si), txt in SPAN.items():
        blk = live[pno][seq]
        sp = blk['spans'][si]
        x0, y0, x1, y1 = sp['rect']
        right = next_right(pno, y0, x0)
        if right is None:
            cb = col_right(pno, x0)
            right = max(blk['rect'][2], cb if cb is not None else blk['rect'][2])
        work.setdefault(pno, []).append((pymupdf.Rect(x0, y0, x1, y1),
                                         pymupdf.Rect(x0, y0, max(right, x1), y1),
                                         txt, SIMSUN, sp['size'], 0, True))

    for (pno, (x0, y0, x1, y1)), (style, txt) in RECT.items():
        ff, align = style_font(style)
        r = pymupdf.Rect(x0, y0, x1, y1)
        work.setdefault(pno, []).append((r, r, txt, ff, 10.0, align, False))

    # 4) 绘制中文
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
                    # 注意 pymupdf 反直觉语义: warn=False 时溢出抛 ValueError（实测 1.28.x）
                    tw.fill_textbox(draw, txt, font=font, fontsize=size, lineheight=1.1,
                                    align=align, warn=False)
                    tw.write_text(page, color=(0, 0, 0))
                    placed = True
                    break
                except ValueError:
                    size = round(size - 0.2, 2)
            if not placed:
                tw = pymupdf.TextWriter(page.rect)
                tw.fill_textbox(draw, txt, font=font, fontsize=min_size, lineheight=1.1,
                                align=align, warn=True)  # 只告警不抛错，写出能放下的部分
                tw.write_text(page, color=(0, 0, 0))
                print('WARN page %d fallback min-size（文本可能截断，请缩短译文）: %r' % (page.number + 1, txt[:20]))

    # 5) 逐页处理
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
            bad_fonts = []
            for f in page.get_fonts():
                try:
                    _, _, _, content = doc.extract_font(f[0])
                    font_by_xref[f[0]] = pymupdf.Font(fontbuffer=content)
                except Exception:
                    bad_fonts.append(f[3])
            if bad_fonts:
                print('WARN page %d: %d 个字体无法提取（未嵌入），使用它们的保留文本将丢失: %s'
                      % (pno, len(bad_fonts), ', '.join(bad_fonts[:5])))
            xref_by_name = {f[3].split('+')[-1]: f[0] for f in page.get_fonts()}
            # 与 live_blocks 相同的枚举规则：跳过图片块，只数有 span 的文本块
            spans_all = []
            seq = -1
            for blk in d['blocks']:
                if blk['type'] != 0:
                    continue
                blk_spans = [sp for line in blk['lines'] for sp in line['spans']]
                if not blk_spans:
                    continue
                seq += 1
                for si, sp in enumerate(blk_spans):
                    spans_all.append({'seq': seq, 's': si, 'text': sp['text'],
                                      'rect': [round(v, 2) for v in sp['bbox']],
                                      'size': round(sp['size'], 2),
                                      'xref': xref_by_name.get(sp['font'].split('+')[-1])})
            for b in live[pno]:
                page.add_redact_annot(pymupdf.Rect(b['rect']) + (-1, -1, 1, 1))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                                  graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                  text=pymupdf.PDF_REDACT_TEXT_REMOVE)
            ink_off = {}

            def measure(xref, ch, size):
                """按 (字体, 字符, 字号) 标定 origin->提取bbox左上 的偏移（各字体 em 框/基线不同）"""
                key = (xref, ch, round(size, 1))
                if key in ink_off:
                    return ink_off[key]
                font = font_by_xref[xref]
                td = pymupdf.open()
                tp = td.new_page(width=200, height=200)
                tw = pymupdf.TextWriter(tp.rect)
                tw.append((10, 100), ch, font=font, fontsize=size)
                tw.write_text(tp, color=(0, 0, 0))
                bbox = None
                for blk2 in tp.get_text('dict')['blocks']:
                    if blk2['type'] != 0:
                        continue
                    for line in blk2['lines']:
                        for sp2 in line['spans']:
                            if sp2['text'] == ch:
                                bbox = sp2['bbox']
                td.close()
                ink_off[key] = (10 - bbox[0], 100 - bbox[1]) if bbox else (0, 0)
                return ink_off[key]

            # 本页被中文翻译覆盖的 span：(块seq, span序号) 集合 —— 这些绝不能重绘
            covered = set()
            for (pg, seq2, si), _ in SPAN.items():
                if pg == pno:
                    covered.add((seq2, si))
            for (pg, seq2), _ in PARA.items():
                if pg == pno:
                    for sp in spans_all:
                        if sp['seq'] == seq2:
                            covered.add((sp['seq'], sp['s']))
            for (pg, (x0, y0, x1, y1)), _ in RECT.items():
                if pg == pno:
                    for sp in spans_all:
                        cx = (sp['rect'][0] + sp['rect'][2]) / 2.0
                        cy = (sp['rect'][1] + sp['rect'][3]) / 2.0
                        if x0 <= cx <= x1 and y0 <= cy <= y1:
                            covered.add((sp['seq'], sp['s']))
            kept, lost = 0, []
            for sp in spans_all:
                if (sp['seq'], sp['s']) in covered:
                    continue
                font = font_by_xref.get(sp['xref'])
                if font is None:
                    lost.append(sp['text'][:20])
                    continue
                ox, oy = measure(sp['xref'], sp['text'][0], sp['size'])
                r = pymupdf.Rect(sp['rect'])
                tw = pymupdf.TextWriter(page.rect)
                tw.append((r.x0 + ox, r.y0 + oy), sp['text'], font=font, fontsize=sp['size'])
                tw.write_text(page, color=(0, 0, 0))
                kept += 1
            if lost:
                print('WARN page %d: %d 个保留 span 未能重绘（字体不可用）: %s'
                      % (pno, len(lost), lost[:5]))
            draw_items(page, items)
            print('page %d (redraw): %d items, %d spans 重绘' % (pno, len(items), kept))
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
