"""改色核心：页面/母版/版式中的形状、线条、渐变、图案、阴影、文字。

规则依据 reference/需求与规则.md。所有比较都针对旧主题色快照进行。
"""
from __future__ import annotations

from lxml import etree

import mapping as M
from ooxml import NS, Package, localname, qn
from theme_inspect import PRST_COLORS, SCHEME_ALIAS

MATCH_TOLERANCE = 10.0      # ΔE2000 匹配旧主题色容差
DARK_FILL_LUM = 0.35        # 对比度：深色阈值
LIGHT_FILL_LUM = 0.65       # 对比度：浅色阈值

WHITE = '#FFFFFF'
BLACK = '#000000'


class Ctx:
    """一次改色的上下文：旧主题快照 + 新着色 + 循环计数 + 变更日志。"""

    def __init__(self, theme_colors: dict[str, str], new_accents: list[str],
                 part_name: str, page: int | None = None):
        self.theme_colors = theme_colors
        self.old_accents = [theme_colors.get(f'accent{i}', '#000000') for i in range(1, 7)]
        self.new_accents = [M.normalize_hex(c) for c in new_accents]
        assert len(self.new_accents) == 6
        self.part = part_name
        self.page = page
        self.cycle = 0
        self.changes: list[dict] = []

    # ---------------------------------------------------------- 循环与日志

    def next_accent(self, reason: str) -> str:
        c = self.new_accents[self.cycle % 6]
        self.cycle += 1
        return c

    def log(self, kind: str, old: str | None, new: str | None, rule: str, where: str = ''):
        self.changes.append({
            'part': self.part, 'page': self.page, 'kind': kind,
            'old': old, 'new': new, 'rule': rule, 'where': where,
        })


# ---------------------------------------------------------------- 颜色解析

def resolve_clr(clr_el, theme_colors: dict[str, str]) -> str | None:
    """把 srgbClr/schemeClr/sysClr/prstClr 元素解析为 hex（含 lumMod/lumOff）。"""
    tag = localname(clr_el)
    base = None
    if tag == 'srgbClr':
        base = clr_el.get('val')
    elif tag == 'sysClr':
        base = clr_el.get('lastClr') or clr_el.get('val')
    elif tag == 'prstClr':
        base = PRST_COLORS.get(clr_el.get('val'))
    elif tag == 'schemeClr':
        name = SCHEME_ALIAS.get(clr_el.get('val'), clr_el.get('val'))
        base = theme_colors.get(name)
        if base:
            h, l, s = M.hex_to_hls(base)
            for mod in clr_el:
                mtag = localname(mod)
                if mtag == 'lumMod':
                    l *= int(mod.get('val')) / 100000.0
                elif mtag == 'lumOff':
                    l += int(mod.get('val')) / 100000.0
            return M.hls_to_hex(h, l, s)
    if not base:
        return None
    try:
        return M.normalize_hex(base)
    except ValueError:
        return None


def first_color_child(parent):
    """solidFill/fgClr/bgClr/gs/outerShdw 下的第一个颜色元素。"""
    if parent is None:
        return None
    for tag in ('a:srgbClr', 'a:schemeClr', 'a:sysClr', 'a:prstClr'):
        el = parent.find(qn(tag))
        if el is not None:
            return el
    return None


def replace_color(parent, new_hex: str, keep_alpha: bool = True):
    """把 parent（solidFill/gs/fgClr/bgClr/outerShdw...）的颜色子元素替换为显式 srgbClr。

    保留原颜色元素下的 a:alpha（透明度）。
    """
    old = first_color_child(parent)
    alpha = None
    if keep_alpha and old is not None:
        a = old.find(qn('a:alpha'))
        if a is not None:
            alpha = a.get('val')
    for ch in list(parent):
        parent.remove(ch)
    c = etree.SubElement(parent, qn('a:srgbClr'))
    c.set('val', new_hex.lstrip('#'))
    if alpha is not None:
        etree.SubElement(c, qn('a:alpha')).set('val', alpha)


# ---------------------------------------------------------------- 形状遍历

SHAPE_TAGS = {'sp', 'cxnSp', 'graphicFrame', 'pic', 'grpSp'}


def _xfrm_of(el, ln: str):
    if ln == 'graphicFrame':
        return el.find(qn('p:xfrm'))
    spPr = el.find(qn('p:spPr'))
    if spPr is None:
        return None
    return spPr.find(qn('a:xfrm'))


def _off_of(xfrm):
    off = xfrm.find(qn('a:off')) if xfrm is not None else None
    return (int(off.get('y', 0)) if off is not None else 0,
            int(off.get('x', 0)) if off is not None else 0)


def collect_shapes(spTree, px=0.0, py=0.0, sx=1.0, sy=1.0, out=None):
    """递归收集形状为 (top, left, el)，坐标为 slide 绝对 EMU（阅读顺序排序用）。

    组的子坐标按 chOff/chExt -> off/ext 换算。
    """
    if out is None:
        out = []
    for child in spTree:
        ln = localname(child)
        if ln not in SHAPE_TAGS:
            continue
        if ln == 'grpSp':
            gx = child.find(qn('p:grpSpPr') + '/' + qn('a:xfrm'))
            goff = gx.find(qn('a:off')) if gx is not None else None
            gext = gx.find(qn('a:ext')) if gx is not None else None
            choff = gx.find(qn('a:chOff')) if gx is not None else None
            chext = gx.find(qn('a:chExt')) if gx is not None else None
            ox = int(goff.get('x', 0)) if goff is not None else 0
            oy = int(goff.get('y', 0)) if goff is not None else 0
            ex = int(gext.get('cx', 1)) if gext is not None else 1
            ey = int(gext.get('cy', 1)) if gext is not None else 1
            cox = int(choff.get('x', 0)) if choff is not None else 0
            coy = int(choff.get('y', 0)) if choff is not None else 0
            cex = int(chext.get('cx', ex)) if chext is not None else ex
            cey = int(chext.get('cy', ey)) if chext is not None else ey
            nsx = sx * (ex / cex if cex else 1)
            nsy = sy * (ey / cey if cey else 1)
            # abs = 父偏移 + (子偏移 - chOff) * scale
            npx = px + ox * sx - cox * nsx
            npy = py + oy * sy - coy * nsy
            collect_shapes(child, npx, npy, nsx, nsy, out)
        else:
            top, left = _off_of(_xfrm_of(child, ln))
            out.append((py + top * sy, px + left * sx, child))
    return out


def reading_order(root) -> list:
    spTree = root.find(qn('p:cSld') + '/' + qn('p:spTree'))
    if spTree is None:
        return []
    shapes = collect_shapes(spTree)
    shapes.sort(key=lambda t: (round(t[0], -5), round(t[1], -5)))
    return [el for _, _, el in shapes]


# ---------------------------------------------------------------- 单个形状

def _match_old_accent(ctx: Ctx, hexcol: str) -> int | None:
    """返回匹配到的旧着色下标（ΔE<容差），无则 None。"""
    i, d = M.nearest_palette(hexcol, ctx.old_accents)
    return i if d < MATCH_TOLERANCE else None


def process_fill(spPr, ctx: Ctx, shape_label: str) -> str | None:
    """处理填充，返回该形状分配到的着色（无则 None）。"""
    accent = None
    if spPr is None:
        return None
    # 纹理/图片填充：不改，且不分配着色
    if spPr.find(qn('a:blipFill')) is not None:
        return None

    solid = spPr.find(qn('a:solidFill'))
    if solid is not None and len(solid):
        orig = resolve_clr(solid[0], ctx.theme_colors)
        if orig:
            idx = _match_old_accent(ctx, orig)
            if idx is not None:
                accent = ctx.new_accents[idx]
                replace_color(solid, accent)
                ctx.log('fill', orig, accent, f'mapped accent{idx + 1}', shape_label)
            elif M.is_neutral(orig):
                ctx.log('fill', orig, orig, 'kept-neutral', shape_label)
            else:
                accent = ctx.next_accent('fill')
                replace_color(solid, accent)
                ctx.log('fill', orig, accent, 'cycled', shape_label)

    grad = spPr.find(qn('a:gradFill'))
    if grad is not None:
        gs_list = [gs for gs in grad.iter(qn('a:gs')) if len(gs)]
        if gs_list:
            origs = [resolve_clr(gs[0], ctx.theme_colors) for gs in gs_list]
            idx = next((i for i, o in enumerate(origs) if o and _match_old_accent(ctx, o) is not None), None)
            if idx is not None:
                mapped = [_match_old_accent(ctx, o) for o in origs if o]
                mapped = [m for m in mapped if m is not None]
                accent = ctx.new_accents[mapped[0]]
                rule = f'mapped accent{mapped[0] + 1}'
            elif all(o is None or M.is_neutral(o) for o in origs):
                ctx.log('gradient', ','.join(filter(None, origs)), None, 'kept-neutral', shape_label)
                return accent
            else:
                accent = ctx.next_accent('gradient')
                rule = 'cycled'
            h, l_acc, s = M.hex_to_hls(accent)
            # 深浅规律按“相对首个 stop 的比率”重放到新主题色上，
            # 而不是继承旧颜色的绝对亮度（旧主题偏深/偏浅会导致渐变偏离新色）。
            l_ref = next((M.hex_to_hls(o)[1] for o in origs if o), None)
            for gs, o in zip(gs_list, origs):
                if o:
                    _, l0, _ = M.hex_to_hls(o)
                    if l_ref:
                        ratio = min(max(l0 / l_ref, 0.0), 2.0)
                        l_new = min(max(l_acc * ratio, 0.0), 1.0)
                    else:
                        l_new = l_acc
                    new_stop = M.hls_to_hex(h, l_new, s)
                else:
                    new_stop = accent
                replace_color(gs, new_stop)
                ctx.log('gradient', o, new_stop, rule, shape_label)

    patt = spPr.find(qn('a:pattFill'))
    if patt is not None:
        fg = patt.find(qn('a:fgClr'))
        bg = patt.find(qn('a:bgClr'))
        fg_hex = resolve_clr(fg[0], ctx.theme_colors) if fg is not None and len(fg) else None
        bg_hex = resolve_clr(bg[0], ctx.theme_colors) if bg is not None and len(bg) else None
        fg_color = fg_hex is not None and not M.is_neutral(fg_hex)
        bg_color = bg_hex is not None and not M.is_neutral(bg_hex)
        if fg_color or bg_color:
            if accent is None:
                seed = fg_hex if fg_color else bg_hex
                idx = _match_old_accent(ctx, seed) if seed else None
                if idx is not None:
                    accent = ctx.new_accents[idx]
                else:
                    accent = ctx.next_accent('pattern')
            if fg_color:
                replace_color(fg, accent)
                ctx.log('pattern-fg', fg_hex, accent, 'themed', shape_label)
            if bg_color:
                new_bg = M.blend_with_white(accent)
                replace_color(bg, new_bg)
                ctx.log('pattern-bg', bg_hex, new_bg, 'themed-light', shape_label)
    return accent


def process_line(spPr, ctx: Ctx, shape_accent: str | None, shape_label: str):
    if spPr is None:
        return
    ln = spPr.find(qn('a:ln'))
    if ln is None:
        return
    solid = ln.find(qn('a:solidFill'))
    if solid is None or not len(solid):
        return
    orig = resolve_clr(solid[0], ctx.theme_colors)
    if not orig:
        return
    idx = _match_old_accent(ctx, orig)
    if idx is not None:
        new = ctx.new_accents[idx]
        replace_color(solid, new)
        ctx.log('line', orig, new, f'mapped accent{idx + 1}', shape_label)
    elif M.is_neutral(orig):
        ctx.log('line', orig, orig, 'kept-neutral', shape_label)
    else:
        new = shape_accent or ctx.next_accent('line')
        replace_color(solid, new)
        ctx.log('line', orig, new,
                'follows-fill' if shape_accent else 'cycled', shape_label)


def process_shadow(spPr, ctx: Ctx, shape_accent: str | None, shape_label: str):
    if spPr is None:
        return
    for tag in ('a:effectLst', 'a:effectDag'):
        eff = spPr.find(qn(tag))
        if eff is None:
            continue
        for shd in eff.iter():
            if localname(shd) not in ('outerShdw', 'innerShdw'):
                continue
            clr = first_color_child(shd)
            if clr is None:
                continue
            orig = resolve_clr(clr, ctx.theme_colors)
            if not orig or M.is_neutral(orig):
                continue
            new = M.darker(shape_accent or orig)
            replace_color(shd, new)
            ctx.log('shadow', orig, new,
                    'accent-darker' if shape_accent else 'self-darker', shape_label)


def process_text(el, ctx: Ctx, shape_accent: str | None, shape_label: str):
    txBody = el.find(qn('p:txBody'))
    if txBody is None:
        return
    _process_txBody(txBody, ctx, shape_accent, shape_label)


def _process_txBody(txBody, ctx: Ctx, shape_accent: str | None, shape_label: str):
    """文字规则：旧主题色映射；近黑/白字随形状新填充做对比度互换；其余不动。"""
    fill_lum = M.rel_luminance(shape_accent) if shape_accent else None
    for rPr in txBody.iter():
        if localname(rPr) not in ('rPr', 'defRPr', 'endParaRPr'):
            continue
        sf = rPr.find(qn('a:solidFill'))
        if sf is None or not len(sf):
            continue
        clr_el = sf[0]
        orig = resolve_clr(clr_el, ctx.theme_colors)
        if not orig:
            continue
        scheme_name = clr_el.get('val') if localname(clr_el) == 'schemeClr' else None
        if scheme_name:
            name = SCHEME_ALIAS.get(scheme_name, scheme_name)
            if name.startswith('accent'):
                idx = int(name[6]) - 1
                new = ctx.new_accents[idx]
                replace_color(sf, new)
                ctx.log('text', orig, new, f'mapped accent{idx + 1}', shape_label)
                continue
            continue  # 文字/背景色引用：主题未改，不动
        idx = _match_old_accent(ctx, orig)
        if idx is not None:
            new = ctx.new_accents[idx]
            replace_color(sf, new)
            ctx.log('text', orig, new, f'mapped accent{idx + 1}', shape_label)
        elif M.is_neutral(orig) and fill_lum is not None:
            if fill_lum < DARK_FILL_LUM and M.is_near_black(orig):
                replace_color(sf, WHITE)
                ctx.log('text', orig, WHITE, 'contrast-on-dark', shape_label)
            elif fill_lum > LIGHT_FILL_LUM and M.is_near_white(orig):
                replace_color(sf, BLACK)
                ctx.log('text', orig, BLACK, 'contrast-on-light', shape_label)


def process_table(el, ctx: Ctx, shape_label: str):
    """表格：同一行内相同原始颜色的单元格分配同一新色（整行单色保持单色）；
    每行按首次出现顺序参与循环；单元格文字按规则五处理（含对比度）。"""
    tbl = el.find('.//' + qn('a:tbl'))
    if tbl is None:
        return
    for r_i, tr in enumerate(tbl.findall(qn('a:tr'))):
        tcs = tr.findall(qn('a:tc'))
        # 第一遍：收集每格原始填充色
        origs = []
        for tc in tcs:
            tcPr = tc.find(qn('a:tcPr'))
            h = None
            if tcPr is not None:
                sf = tcPr.find(qn('a:solidFill'))
                if sf is not None and len(sf):
                    h = resolve_clr(sf[0], ctx.theme_colors)
            origs.append(h)
        # 第二遍：每行每种颜色一次决策（映射/保留/占一个循环位）
        decision: dict[str, str | None] = {}
        for h in origs:
            if h is None or h in decision:
                continue
            idx = _match_old_accent(ctx, h)
            if idx is not None:
                decision[h] = ctx.new_accents[idx]
            elif M.is_neutral(h):
                decision[h] = None  # 不动
            else:
                decision[h] = ctx.next_accent('cell')
        # 第三遍：应用并处理文字
        for c_i, tc in enumerate(tcs):
            cell_label = f'{shape_label}.r{r_i}c{c_i}'
            accent = None
            h = origs[c_i]
            if h is not None and h in decision:
                new = decision[h]
                if new is not None:
                    tcPr = tc.find(qn('a:tcPr'))
                    sf = tcPr.find(qn('a:solidFill'))
                    replace_color(sf, new)
                    rule = 'cycled'
                    idx = _match_old_accent(ctx, h)
                    if idx is not None:
                        rule = f'mapped accent{idx + 1}'
                    ctx.log('cell-fill', h, new, rule, cell_label)
                    accent = new
            txBody = tc.find(qn('a:txBody'))
            if txBody is not None:
                _process_txBody(txBody, ctx, accent, cell_label)


def process_background(root, ctx: Ctx):
    """显式背景（bgPr 实心/渐变）：按规则四处理，放在形状之前（最先参与循环）。

    bgRef 背景（引用主题背景样式）不动；图片背景不动。
    """
    bg = root.find(qn('p:cSld') + '/' + qn('p:bg'))
    if bg is None:
        return
    pr = bg.find(qn('p:bgPr'))
    if pr is None:
        return
    process_fill(pr, ctx, 'background')


def process_shape(el, ctx: Ctx, shape_idx: int):
    ln = localname(el)
    label = f'shape#{shape_idx}'
    if ln == 'graphicFrame':
        process_table(el, ctx, label)
        return
    spPr = el.find(qn('p:spPr')) if ln in ('sp', 'cxnSp', 'pic') else None
    accent = process_fill(spPr, ctx, label)
    process_line(spPr, ctx, accent, label)
    process_shadow(spPr, ctx, accent, label)
    if ln in ('sp', 'cxnSp'):
        process_text(el, ctx, accent, label)


def _ancestor_group_fill(el):
    """沿祖先组链找第一个填充声明；无组声明返回 None。"""
    p = el.getparent()
    while p is not None:
        if localname(p) == 'grpSp':
            gpr = p.find(qn('p:grpSpPr'))
            if gpr is not None:
                for tag in ('a:noFill', 'a:solidFill', 'a:gradFill',
                            'a:blipFill', 'a:pattFill', 'a:grpFill'):
                    if gpr.find(qn(tag)) is not None:
                        return tag
        p = p.getparent()
    return None


def harden_grpfill(root, ctx: Ctx):
    """grpFill 固化：组链上没有任何有效填充（或显式 noFill）的 grpFill 形状，
    改写为显式 noFill——在所有查看器里都保持无填充（WPS 对 grpFill 的空组
    会回退成主题色填充，此固化消除该差异）。组链上有真实填充的 grpFill 不动。"""
    for sp in root.iter():
        if localname(sp) not in ('sp', 'cxnSp'):
            continue
        spPr = sp.find(qn('p:spPr'))
        if spPr is None:
            continue
        gf = spPr.find(qn('a:grpFill'))
        if gf is None:
            continue
        anc = _ancestor_group_fill(sp)
        if anc is None or anc == 'a:noFill':
            nofill = spPr.makeelement(qn('a:noFill'), {})
            spPr.replace(gf, nofill)
            ctx.log('fill', 'grpFill(空继承)', None, 'hardened-noFill')


def recolor_part(root, ctx: Ctx) -> list[dict]:
    """改写一个部件（slide/master/layout），返回变更日志。"""
    process_background(root, ctx)
    harden_grpfill(root, ctx)
    for i, el in enumerate(reading_order(root)):
        process_shape(el, ctx, i)
    return ctx.changes
