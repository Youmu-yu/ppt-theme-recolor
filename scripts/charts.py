"""图表与 SmartArt 配色（best effort，报告中标记抽查）。"""
from __future__ import annotations

import mapping as M
from ooxml import PART_DIAGRAM, localname, qn
from recolor import replace_color, resolve_clr


def recolor_chart(root, new_accents: list[str], log: list[dict], part: str) -> bool:
    """图表：按 c:ser 出现顺序循环分配着色；引用主题色的系列不动。"""
    changed = False
    i = 0
    for ser in root.iter(qn('c:ser')):
        spPr = ser.find(qn('c:spPr'))
        if spPr is None:
            continue
        sf = spPr.find(qn('a:solidFill'))
        if sf is None or not len(sf):
            continue
        if sf[0].tag == qn('a:schemeClr'):
            continue  # 自动跟随主题
        orig = resolve_clr(sf[0], {})
        if not orig or M.is_neutral(orig):
            continue
        new = M.normalize_hex(new_accents[i % 6])
        i += 1
        replace_color(sf, new)
        log.append({'part': part, 'kind': 'chart-series', 'old': orig, 'new': new,
                    'rule': 'cycled', 'check': True})
        changed = True
    return changed


def recolor_diagram(root, new_accents: list[str], log: list[dict], part: str) -> bool:
    """SmartArt：colors/data 部件中的显式彩色 srgbClr 按顺序循环换色。"""
    changed = False
    i = 0
    for el in root.iter():
        if localname(el) != 'srgbClr':
            continue
        val = el.get('val')
        if not val:
            continue
        try:
            orig = M.normalize_hex(val)
        except ValueError:
            continue
        if M.is_neutral(orig):
            continue
        new = M.normalize_hex(new_accents[i % 6])
        i += 1
        el.set('val', new.lstrip('#'))
        log.append({'part': part, 'kind': 'smartart', 'old': orig, 'new': new,
                    'rule': 'cycled', 'check': True})
        changed = True
    return changed


def diagram_parts(pkg) -> list[str]:
    return pkg.names(PART_DIAGRAM)
