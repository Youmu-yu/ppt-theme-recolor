"""apply：按配置执行整套换色（主题 → 页面/母版/版式 → 图表 → SmartArt）。"""
from __future__ import annotations

import mapping as M
from charts import recolor_chart, recolor_diagram
from ooxml import (PART_LAYOUT, PART_MASTER, Package, qn, read_rels,
                   resolve_target, validate_package)
from recolor import Ctx, recolor_part
from theme_inspect import inspect as inspect_themes
from theme_inspect import parse_theme_colors

ACCENT_NAMES = [f'accent{i}' for i in range(1, 7)]


def edit_theme(root, accents6: list[str], overrides: dict[str, str] | None = None):
    """改写 clrScheme：accent1-6 + 可选的 dk1/lt1/dk2/lt2 覆盖。"""
    scheme = root.find('.//' + qn('a:clrScheme'))
    if scheme is None:
        return
    for name, hexcol in zip(ACCENT_NAMES, accents6):
        node = scheme.find(qn('a:' + name))
        if node is None or len(node) == 0:
            continue
        for ch in list(node):
            node.remove(ch)
        c = node.makeelement(qn('a:srgbClr'), {})
        c.set('val', M.normalize_hex(hexcol).lstrip('#'))
        node.append(c)
    for name, hexcol in (overrides or {}).items():
        if name not in ('dk1', 'lt1', 'dk2', 'lt2'):
            continue
        node = scheme.find(qn('a:' + name))
        if node is None:
            continue
        for ch in list(node):
            node.remove(ch)
        c = node.makeelement(qn('a:srgbClr'), {})
        c.set('val', M.normalize_hex(hexcol).lstrip('#'))
        node.append(c)


def run_apply(pkg: Package, config: dict) -> dict:
    """config = {
        'output': str,
        'themes': {theme_part: {'accents': [6 hex], 'overrides': {...}}},
        'slide_theme': {'<page>': theme_part},
    }"""
    info = inspect_themes(pkg)
    theme_old: dict[str, dict] = {t['theme']: t['colors'] for t in info['themes']}
    logs: list[dict] = []
    touched_parts: set[str] = set()

    # 1. 主题部件
    for theme_part, tcfg in config['themes'].items():
        if not pkg.has(theme_part):
            raise KeyError(f'主题部件不存在: {theme_part}')
        accents = [M.normalize_hex(c) for c in tcfg['accents']]
        if len(accents) != 6:
            raise ValueError('accents 必须为 6 个颜色')
        root = pkg.xml(theme_part)
        edit_theme(root, accents, tcfg.get('overrides'))
        pkg.set(theme_part, root)
        touched_parts.add(theme_part)

    def ctx_for(theme_part: str, part_name: str, page: int | None = None) -> Ctx:
        old = theme_old.get(theme_part, {})
        accents = config['themes'][theme_part]['accents']
        return Ctx(old, accents, part_name, page)

    # 2. 页面
    for sl in info['slides']:
        theme_part = config['slide_theme'].get(str(sl['page']))
        if not theme_part:
            continue
        ctx = ctx_for(theme_part, sl['part'], sl['page'])
        root = pkg.xml(sl['part'])
        recolor_part(root, ctx)
        pkg.set(sl['part'], root)
        logs.extend(ctx.changes)
        touched_parts.add(sl['part'])

    # 3. 母版/版式（属于被配置主题的）
    master_theme = {}
    for m in pkg.names(PART_MASTER):
        for rel in read_rels(pkg, m):
            if rel['type'].endswith('/theme'):
                master_theme[m] = resolve_target(m, rel['target'])
    for l in pkg.names(PART_LAYOUT):
        theme_part = None
        for rel in read_rels(pkg, l):
            if rel['type'].endswith('/slideMaster'):
                theme_part = master_theme.get(resolve_target(l, rel['target']))
        if theme_part in config['themes']:
            ctx = ctx_for(theme_part, l)
            root = pkg.xml(l)
            recolor_part(root, ctx)
            pkg.set(l, root)
            logs.extend(ctx.changes)
            touched_parts.add(l)
    for m, theme_part in master_theme.items():
        if theme_part in config['themes']:
            ctx = ctx_for(theme_part, m)
            root = pkg.xml(m)
            recolor_part(root, ctx)
            pkg.set(m, root)
            logs.extend(ctx.changes)
            touched_parts.add(m)

    # 4. 图表（随所在页面主题）
    for sl in info['slides']:
        theme_part = config['slide_theme'].get(str(sl['page']))
        if not theme_part:
            continue
        accents = config['themes'][theme_part]['accents']
        for rel in read_rels(pkg, sl['part']):
            if rel['type'].endswith('/chart'):
                chart_part = resolve_target(sl['part'], rel['target'])
                if not pkg.has(chart_part) or chart_part in touched_parts:
                    continue
                root = pkg.xml(chart_part)
                before = len(logs)
                if recolor_chart(root, accents, logs, chart_part):
                    for c in logs[before:]:
                        c.setdefault('page', sl['page'])
                        c['check'] = True
                    pkg.set(chart_part, root)
                    touched_parts.add(chart_part)

    # 5. SmartArt（随所在页面主题，best effort）
    for sl in info['slides']:
        theme_part = config['slide_theme'].get(str(sl['page']))
        if not theme_part:
            continue
        accents = config['themes'][theme_part]['accents']
        for rel in read_rels(pkg, sl['part']):
            if '/diagram' not in rel['type']:
                continue
            dpart = resolve_target(sl['part'], rel['target'])
            if not pkg.has(dpart) or dpart in touched_parts:
                continue
            root = pkg.xml(dpart)
            before = len(logs)
            if recolor_diagram(root, accents, logs, dpart):
                for c in logs[before:]:
                    c.setdefault('page', sl['page'])
                    c['check'] = True
                pkg.set(dpart, root)
                touched_parts.add(dpart)

    # 6. 保存 + 校验
    pkg.save(config['output'])
    errors = validate_package(config['output'])
    return {
        'output': config['output'],
        'logs': logs,
        'theme_old': {t: theme_old[t] for t in config['themes'] if t in theme_old},
        'themes_config': config['themes'],
        'validation_errors': errors,
        'touched_parts': sorted(touched_parts),
    }
