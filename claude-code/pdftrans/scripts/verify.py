#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify.py — 翻译后 PDF 验证脚本

用法: python verify.py <原pdf> <中文pdf>
检查: 图片数量、数字单元格一致、span 重叠、墨迹覆盖率、残留英文提示。
"""
import sys, re
import pymupdf

sys.stdout.reconfigure(encoding='utf-8')

LIG = {'\ufb00': 'ff', '\ufb01': 'fi', '\ufb02': 'fl', '\ufb03': 'ffi', '\ufb04': 'ffl'}


def norm(s):
    for k, v in LIG.items():
        s = s.replace(k, v)
    return re.sub(r'\s+', '', s)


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
    src, out = sys.argv[1], sys.argv[2]
    s = pymupdf.open(src)
    o = pymupdf.open(out)
    ok = True

    # 图片一致
    for p in range(o.page_count):
        if len(s[p].get_images(full=True)) != len(o[p].get_images(full=True)):
            print('WARN 图片数量不一致 page', p + 1)
            ok = False

    # 数字单元格一致（表格页）
    for p in range(o.page_count):
        a, b = num_cells(s, p), num_cells(o, p)
        missing = [x for x in a if x not in b]
        if missing:
            print('WARN 页 %d 数字单元格缺失 %d 个（多为替换段落内的数字或 0.1pt 偏移）: %s'
                  % (p + 1, len(missing), missing[:5]))
            ok = False

    # span 重叠（重绘页符号字体的大 em 框会造成伪影，需人工判断）
    for p in range(o.page_count):
        d = o[p].get_text('dict')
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
                        print('WARN 重叠 页 %d: %r vs %r' % (p + 1, spans[i][1][:20], spans[j][1][:20]))
                        ok = False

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

    for p in range(o.page_count):
        d1, t1 = ink(s, p)
        d2, t2 = ink(o, p)
        r1, r2 = d1 / t1, d2 / t2
        if abs(r2 - r1) > 0.25 * r1 and r1 > 0.005:
            print('INFO 页 %d 墨迹比 %.2f -> %.2f（中文更紧凑或行数减少属正常）' % (p + 1, r1, r2))

    # 残留英文提示
    full = '\n'.join(o[p].get_text('text') for p in range(o.page_count))
    for en in ('Figure ', 'Table ', 'convolutional network', 'max-pooling', 'Abstract'):
        if en in full:
            print('INFO 残留英文片段（检查是否在参考文献/图内标注等预期位置）: %r' % en)

    print('verify done:', 'PASS' if ok else 'ISSUES FOUND')
    s.close()
    o.close()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
