#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify.py — 翻译后 PDF 验证脚本

用法:
  python verify.py <原pdf> <译文pdf>                  # 全量验证
  python verify.py <原pdf> <译文pdf> --pages 3-5,7    # 只验证指定页（配合分批翻译）

检查: 图片数量、数字单元格一致、span 重叠、墨迹覆盖率、残留英文提示。
输出: stdout 只给摘要（分类计数 + 每类前 5 条）；明细写入译文同目录 _verify_report.txt。
退出码: 0=PASS, 1=有 WARN。
"""
import sys, re, os
from collections import Counter
import pymupdf

sys.stdout.reconfigure(encoding='utf-8')

LIG = {'ﬀ': 'ff', 'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬃ': 'ffi', 'ﬄ': 'ffl'}


def norm(s):
    for k, v in LIG.items():
        s = s.replace(k, v)
    return re.sub(r'\s+', '', s)


def parse_pages(spec, npages):
    res = set()
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-', 1)
            res.update(range(int(a), int(b) + 1))
        else:
            res.add(int(part))
    bad = [p for p in res if not (1 <= p <= npages)]
    if bad:
        sys.exit('ERROR: --pages 页码超出范围 %s（文档共 %d 页）' % (bad, npages))
    return res


def num_cells(pdf, p):
    d = pdf[p].get_text('dict')
    nums = []
    for blk in d['blocks']:
        if blk['type'] != 0:
            continue
        for line in blk['lines']:
            for sp in line['spans']:
                t = sp['text']
                if re.fullmatch(r'[\d×/\.KMB\-%()#]+', t) and t.strip():
                    nums.append((round(sp['bbox'][0], 1), round(sp['bbox'][1], 1), t))
    return nums


def main():
    args = sys.argv[1:]
    pages_spec = None
    if '--pages' in args:
        i = args.index('--pages')
        try:
            pages_spec = args[i + 1]
        except IndexError:
            sys.exit('ERROR: --pages 用法: --pages 3-5,7')
        del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) < 2:
        sys.exit('ERROR: 用法: python verify.py <原pdf> <译文pdf> [--pages 3-5,7]')
    src, out = args[0], args[1]
    s = pymupdf.open(src)
    o = pymupdf.open(out)
    if pages_spec:
        pages = parse_pages(pages_spec, min(s.page_count, o.page_count))
    else:
        pages = set(range(1, o.page_count + 1))

    report = []  # (level, category, msg)

    # 图片一致
    for p in sorted(pages):
        if len(s[p - 1].get_images(full=True)) != len(o[p - 1].get_images(full=True)):
            report.append(('WARN', '图片', '图片数量不一致 page %d' % p))

    # 数字单元格一致（表格页）
    for p in sorted(pages):
        a, b = num_cells(s, p - 1), num_cells(o, p - 1)
        missing = [x for x in a if x not in b]
        if missing:
            report.append(('WARN', '数字', '页 %d 数字单元格缺失 %d 个（多为替换段落内的数字或 0.1pt 偏移）: %s'
                           % (p, len(missing), missing[:5])))

    # span 重叠（重绘页符号字体的大 em 框会造成伪影，需人工判断）
    for p in sorted(pages):
        d = o[p - 1].get_text('dict')
        spans = []
        for blk in d['blocks']:
            if blk['type'] != 0:
                continue
            for line in blk['lines']:
                for sp in line['spans']:
                    spans.append((pymupdf.Rect(sp['bbox']), sp['text']))
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                if spans[i][0].intersects(spans[j][0]) and (spans[i][0] & spans[j][0]).get_area() > 1.0:
                    if spans[i][1].strip() and spans[j][1].strip():
                        report.append(('WARN', '重叠', '页 %d: %r vs %r' % (p, spans[i][1][:20], spans[j][1][:20])))

    # 墨迹覆盖率对比（阈值 128, 150dpi, 抽样）
    def ink(pdf, p):
        pix = pdf[p].get_pixmap(dpi=150)
        dark = 0
        for y in range(0, pix.height, 2):
            for x in range(0, pix.width, 2):
                r, g, b = pix.pixel(x, y)[:3]
                if r < 128 and g < 128 and b < 128:
                    dark += 1
        return dark, pix.width * pix.height // 4

    for p in sorted(pages):
        d1, t1 = ink(s, p - 1)
        d2, t2 = ink(o, p - 1)
        r1, r2 = d1 / t1, d2 / t2
        if abs(r2 - r1) > 0.25 * r1 and r1 > 0.005:
            report.append(('INFO', '墨迹', '页 %d 墨迹比 %.2f -> %.2f（中文更紧凑或行数减少属正常）' % (p, r1, r2)))

    # 残留英文提示
    full = '\n'.join(o[p - 1].get_text('text') for p in sorted(pages))
    for en in ('Figure ', 'Table ', 'convolutional network', 'max-pooling', 'Abstract'):
        if en in full:
            report.append(('INFO', '残留英文', '片段 %r（检查是否在参考文献/图内标注等预期位置）' % en))

    # ---- 摘要输出 ----
    warns = [r for r in report if r[0] == 'WARN']
    infos = [r for r in report if r[0] == 'INFO']
    wc = Counter(r[1] for r in warns)
    ic = Counter(r[1] for r in infos)
    scope = '页 %s' % pages_spec if pages_spec else '全部 %d 页' % o.page_count
    print('== verify 摘要（%s）==' % scope)
    if warns:
        for cat, n in wc.items():
            print('WARN[%s] x%d' % (cat, n))
            for r in [r for r in warns if r[1] == cat][:5]:
                print('  ' + r[2])
    else:
        print('WARN: 无')
    if infos:
        print('INFO: ' + ', '.join('%s x%d' % (c, n) for c, n in ic.items()))
    reportpath = os.path.join(os.path.dirname(os.path.abspath(out)) or '.', '_verify_report.txt')
    with open(reportpath, 'w', encoding='utf-8') as f:
        for lv, cat, msg in report:
            f.write('%s[%s] %s\n' % (lv, cat, msg))
    ok = not warns
    print('verify done: %s（明细: %s）' % ('PASS' if ok else 'ISSUES FOUND', reportpath))
    s.close()
    o.close()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
