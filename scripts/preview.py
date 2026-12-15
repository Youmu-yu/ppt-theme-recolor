"""改色前后对比示意图（无渲染器环境下用形状几何绘制示意预览）。

绘制：形状矩形（实心填充色/渐变首 stop/图案前景色）、线条轮廓、文字标记。
仅用于快速核对改色效果，不追求与 PowerPoint 渲染一致。
"""
from __future__ import annotations

import mapping as M
from ooxml import Package, localname, qn, slide_order, slide_size
from recolor import collect_shapes, first_color_child, resolve_clr
from theme_inspect import parse_theme_colors

from PIL import Image, ImageDraw


def _fill_sample(spPr, theme_colors: dict) -> str | None:
    if spPr is None:
        return None
    solid = spPr.find(qn('a:solidFill'))
    if solid is not None and len(solid):
        return resolve_clr(solid[0], theme_colors)
    grad = spPr.find(qn('a:gradFill'))
    if grad is not None:
        stops = [gs for gs in grad.iter(qn('a:gs')) if len(gs)]
        if stops:
            cols = [resolve_clr(gs[0], theme_colors) for gs in stops]
            cols = [c for c in cols if c]
            if cols:
                rs = sum(M.hex_to_rgb(c)[0] for c in cols) // len(cols)
                gs_ = sum(M.hex_to_rgb(c)[1] for c in cols) // len(cols)
                bs = sum(M.hex_to_rgb(c)[2] for c in cols) // len(cols)
                return M.rgb_to_hex((rs, gs_, bs))
    patt = spPr.find(qn('a:pattFill'))
    if patt is not None:
        fg = patt.find(qn('a:fgClr'))
        if fg is not None:
            c = first_color_child(fg)
            if c is not None:
                return resolve_clr(c, theme_colors)
    return None


def _line_sample(spPr, theme_colors: dict) -> str | None:
    if spPr is None:
        return None
    ln = spPr.find(qn('a:ln'))
    if ln is None:
        return None
    solid = ln.find(qn('a:solidFill'))
    if solid is not None and len(solid):
        return resolve_clr(solid[0], theme_colors)
    return None


def render_slide(pkg: Package, page: int, out_path: str,
                 theme_colors: dict | None = None, width: int = 960) -> str:
    """把指定页画成示意图 PNG。"""
    slides = slide_order(pkg)
    part = slides[page - 1]
    cx, cy = slide_size(pkg)
    scale = width / cx
    height = int(cy * scale)
    img = Image.new('RGB', (width, height), '#F2F2F2')
    d = ImageDraw.Draw(img)
    root = pkg.xml(part)
    spTree = root.find(qn('p:cSld') + '/' + qn('p:spTree'))
    if spTree is None:
        img.save(out_path)
        return out_path
    if theme_colors is None:
        # 用该页主题的 clrScheme 解析 schemeClr
        from theme_inspect import inspect as _inspect
        info = _inspect(pkg)
        for sl in info['slides']:
            if sl['part'] == part and sl['theme']:
                theme_colors = parse_theme_colors(pkg, sl['theme'])
                break
    theme_colors = theme_colors or {}
    for top, left, el in collect_shapes(spTree):
        ln = localname(el)
        spPr = el.find(qn('p:spPr')) if ln in ('sp', 'cxnSp', 'pic') else None
        xfrm = None
        if spPr is not None:
            xfrm = spPr.find(qn('a:xfrm'))
        elif ln == 'graphicFrame':
            xfrm = el.find(qn('p:xfrm'))
        if xfrm is None:
            continue
        off = xfrm.find(qn('a:off'))
        ext = xfrm.find(qn('a:ext'))
        if off is None or ext is None:
            continue
        x0 = int(int(off.get('x', 0)) * scale)
        y0 = int(int(off.get('y', 0)) * scale)
        x1 = x0 + max(2, int(int(ext.get('cx', 0)) * scale))
        y1 = y0 + max(2, int(int(ext.get('cy', 0)) * scale))
        fill = _fill_sample(spPr, theme_colors)
        line = _line_sample(spPr, theme_colors)
        d.rectangle([x0, y0, x1, y1], fill=fill or '#FFFFFF',
                    outline=line or '#BBBBBB', width=2)
        if el.find(qn('p:txBody')) is not None:
            d.rectangle([x0 + 2, y0 + 2, min(x1, x0 + 14), min(y1, y0 + 14)],
                        fill='#222222')
    img.save(out_path)
    return out_path
