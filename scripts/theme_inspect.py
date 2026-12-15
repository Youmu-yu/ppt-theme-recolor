"""多主题检测与分组：主题部件、母版、版式、页面的引用关系与色值快照。"""
from __future__ import annotations

from ooxml import (NS, Package, PART_THEME, qn, read_rels, resolve_target,
                   slide_order)

CLR_ORDER = ['dk1', 'lt1', 'dk2', 'lt2',
             'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6',
             'hlink', 'folHlink']

# schemeClr 别名 -> clrScheme 名
SCHEME_ALIAS = {'tx1': 'dk1', 'bg1': 'lt1', 'tx2': 'dk2', 'bg2': 'lt2'}


def parse_theme_colors(pkg: Package, theme_part: str) -> dict[str, str]:
    """读取主题 clrScheme，返回 {dk1:'#..', ..., accent1:'#..'}。"""
    root = pkg.xml(theme_part)
    scheme = root.find('.//' + qn('a:clrScheme'))
    colors: dict[str, str] = {}
    if scheme is None:
        return colors
    for name in CLR_ORDER:
        node = scheme.find(qn('a:' + name))
        if node is None or len(node) == 0:
            continue
        child = node[0]
        tag = child.tag
        if tag == qn('a:srgbClr'):
            colors[name] = '#' + (child.get('val') or '000000').upper()
        elif tag == qn('a:sysClr'):
            val = child.get('lastClr') or child.get('val') or '000000'
            colors[name] = '#' + val.upper()
        elif tag == qn('a:prstClr'):
            colors[name] = '#' + PRST_COLORS.get(child.get('val'), '000000')
    return colors


PRST_COLORS = {
    'white': 'FFFFFF', 'black': '000000', 'red': 'FF0000', 'green': '008000',
    'blue': '0000FF', 'yellow': 'FFFF00', 'gray': '808080', 'grey': '808080',
    'darkGray': 'A9A9A9', 'darkGrey': 'A9A9A9', 'lightGray': 'D3D3D3',
    'lightGrey': 'D3D3D3', 'orange': 'FFA500', 'purple': '800080',
    'pink': 'FFC0CB', 'brown': 'A52A2A', 'cyan': '00FFFF', 'magenta': 'FF00FF',
    'lime': '00FF00', 'navy': '000080', 'teal': '008080', 'olive': '808000',
    'maroon': '800000', 'silver': 'C0C0C0',
}


def inspect(pkg: Package) -> dict:
    """返回 {themes:[...], slides:[...]}。

    themes[i]: {theme, colors, masters:[...], layouts:[...], pages:[页码,...]}
    slides: [{page, part, theme, master, layout}]
    """
    slide_parts = slide_order(pkg)
    slides = [{'page': i + 1, 'part': p, 'theme': None, 'master': None, 'layout': None}
              for i, p in enumerate(slide_parts)]

    # slide -> layout -> master
    layout_master: dict[str, str] = {}
    for sl in slides:
        for rel in read_rels(pkg, sl['part']):
            if rel['type'].endswith('/slideLayout'):
                sl['layout'] = resolve_target(sl['part'], rel['target'])
        if sl['layout']:
            for rel in read_rels(pkg, sl['layout']):
                if rel['type'].endswith('/slideMaster'):
                    sl['master'] = resolve_target(sl['layout'], rel['target'])

    # master -> theme
    master_theme: dict[str, str] = {}
    for sl in slides:
        m = sl['master']
        if not m or m in master_theme:
            continue
        for rel in read_rels(pkg, m):
            if rel['type'].endswith('/theme'):
                master_theme[m] = resolve_target(m, rel['target'])

    for sl in slides:
        sl['theme'] = master_theme.get(sl['master'])

    themes = []
    by_theme: dict[str, dict] = {}
    for sl in slides:
        t = sl['theme']
        if not t:
            continue
        if t not in by_theme:
            by_theme[t] = {
                'theme': t,
                'colors': parse_theme_colors(pkg, t),
                'masters': [], 'layouts': [], 'pages': [],
            }
            themes.append(by_theme[t])
        info = by_theme[t]
        if sl['master'] and sl['master'] not in info['masters']:
            info['masters'].append(sl['master'])
        if sl['layout'] and sl['layout'] not in info['layouts']:
            info['layouts'].append(sl['layout'])
        info['pages'].append(sl['page'])

    # 未被任何页面引用、但包内存在的主题/母版也列出（供保留多套时参考）
    known = {t['theme'] for t in themes}
    for t in pkg.names(PART_THEME):
        if t not in known:
            themes.append({
                'theme': t, 'colors': parse_theme_colors(pkg, t),
                'masters': [], 'layouts': [], 'pages': [],
            })
    return {'themes': themes, 'slides': slides}


def format_inspection(result: dict) -> str:
    """给人看的中文清单。"""
    lines = []
    n = len(result['themes'])
    lines.append(f'检测到 **{n}** 套主题色：')
    for i, t in enumerate(result['themes'], 1):
        c = t['colors']
        acc = '、'.join(f'{k}={v}' for k, v in c.items() if k.startswith('accent'))
        pages = '、'.join(map(str, t['pages'])) if t['pages'] else '（无页面直接使用）'
        lines.append(f'{i}. `{t["theme"]}`')
        lines.append(f'   - 着色：{acc}')
        lines.append(f'   - 使用页面：{pages}')
    return '\n'.join(lines)
