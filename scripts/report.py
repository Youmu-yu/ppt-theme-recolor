"""颜色变更报告生成（Markdown + 配色对比图）。

报告分两部分：
一、简单总结 —— 给一般人看：一句话结论、配色变化图、改动分类（人话）、抽查建议
二、专业统计 —— 主题映射表、按规则统计、部件级抽查清单
"""
from __future__ import annotations

import os
from collections import Counter

KIND_LABEL = {
    'fill': '形状填充',
    'gradient': '渐变色',
    'text': '文字颜色',
    'line': '线条颜色',
    'shadow': '阴影颜色',
    'cell-fill': '表格',
    'pattern-fg': '图案前景',
    'pattern-bg': '图案背景',
    'smartart': 'SmartArt',
    'chart': '图表',
}

KIND_ORDER = ['fill', 'gradient', 'text', 'line', 'shadow', 'cell-fill',
              'pattern-fg', 'pattern-bg', 'smartart', 'chart']


# ---------------------------------------------------------------- 配色对比图

def _font(bold: bool, size: int):
    from PIL import ImageFont
    for path in (r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc',
                 r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf'):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _hx(h):
    h = (h or '').lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else (200, 200, 200)


def build_palette_image(result: dict, out_path: str) -> None:
    """每个主题的 旧色→新色 对照图：真实色块 + 色值标签。"""
    from PIL import Image, ImageDraw

    theme_old = result.get('theme_old', {})
    themes_cfg = result.get('themes_config', {})
    blocks = []
    for ti, (theme_part, cfg) in enumerate(themes_cfg.items(), 1):
        old = theme_old.get(theme_part, {})
        pairs, seen = [], set()
        for i in range(6):
            ov = old.get(f'accent{i + 1}')
            nv = cfg['accents'][i]
            key = (ov, nv)
            if ov and nv and key not in seen and ov.upper() != nv.upper():
                seen.add(key)
                pairs.append(key)
        blocks.append((f'主题 {ti}', theme_part, pairs))

    W = 1200
    row_h, pad, top = 150, 60, 90
    H = top + sum(max(1, len(p)) for _, _, p in blocks) * row_h + 60
    img = Image.new('RGB', (W, H), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    f_title, f_lab = _font(True, 40), _font(False, 26)

    dr.text((pad, 30), '配色变化一览（旧 → 新）', font=f_title, fill=(30, 40, 50))
    y = top
    for title, part, pairs in blocks:
        dr.text((pad, y), f'{title}（{part.split("/")[-1]}）', font=_font(True, 30), fill=(30, 40, 50))
        y += 56
        for ov, nv in pairs:
            dr.rounded_rectangle((pad, y, pad + 130, y + 90), radius=12, fill=_hx(ov))
            if (ov or '').upper() == '#FFFFFF':
                dr.rounded_rectangle((pad, y, pad + 130, y + 90), radius=12,
                                     outline=(213, 220, 226), width=3)
            dr.text((pad + 150, y + 28), ov or '?', font=f_lab, fill=(90, 107, 122))
            ax = 430
            dr.polygon([(ax, y + 30), (ax, y + 60), (ax + 45, y + 45)], fill=(176, 190, 201))
            bx = ax + 90
            dr.rounded_rectangle((bx, y, bx + 130, y + 90), radius=12, fill=_hx(nv))
            if (nv or '').upper() == '#FFFFFF':
                dr.rounded_rectangle((bx, y, bx + 130, y + 90), radius=12,
                                     outline=(213, 220, 226), width=3)
            dr.text((bx + 150, y + 28), nv or '?', font=f_lab, fill=(90, 107, 122))
            y += row_h
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    img.save(out_path)


# ---------------------------------------------------------------- Markdown

def build_report(result: dict, img_name: str | None = None) -> str:
    logs = result['logs']
    lines: list[str] = []
    lines.append('# PPT 换色报告')
    lines.append('')
    out = result.get('output')
    if out:
        lines.append(f'- 输出文件：`{out}`')
    errs = result.get('validation_errors') or []
    lines.append(f"- 文件校验：{'✅ 通过' if not errs else '❌ 失败'}")
    for e in errs:
        lines.append(f'  - {e}')
    lines.append('')

    theme_old = result.get('theme_old', {})
    themes_cfg = result.get('themes_config', {})
    n_changes = len([c for c in logs if c.get('new') and c.get('rule') != 'kept-neutral'])
    kept = sum(1 for c in logs if c['rule'] == 'kept-neutral')
    n_themes = len(themes_cfg)

    # ================= 一、简单总结 =================
    lines.append('## 一、简单总结')
    lines.append('')
    lines.append(f'**一句话结论**：{n_themes} 套主题色已完成换装，'
                 f'共调整 {n_changes} 处颜色；图片/纹理填充、无填充形状、黑白灰元素、'
                 f'超链接均未改动。')
    lines.append('')
    if img_name:
        lines.append(f'![配色变化]({img_name})')
        lines.append('')
    # 文字版配色对照（图片打不开的兜底）
    for ti, (theme_part, cfg) in enumerate(themes_cfg.items(), 1):
        old = theme_old.get(theme_part, {})
        uniq, seen = [], set()
        for i in range(6):
            ov, nv = old.get(f'accent{i + 1}'), cfg['accents'][i]
            if ov and nv and (ov, nv) not in seen and ov.upper() != nv.upper():
                seen.add((ov, nv))
                uniq.append((ov, nv))
        if uniq:
            s = '，'.join(f'{o} → {n}' for o, n in uniq)
            lines.append(f'- 主题 {ti}：{s}')
    lines.append('')

    # 改动分类（人话）
    by_kind = Counter(c['kind'] for c in logs
                      if c.get('new') and c['rule'] != 'kept-neutral')
    if by_kind:
        lines.append('**改动都发生在哪**：')
        lines.append('')
        lines.append('| 改了什么 | 多少处 |')
        lines.append('|---|---|')
        for kind in KIND_ORDER:
            if by_kind.get(kind):
                lines.append(f'| {KIND_LABEL.get(kind, kind)} | {by_kind[kind]} |')
        for kind, n in by_kind.items():
            if kind not in KIND_ORDER:
                lines.append(f'| {KIND_LABEL.get(kind, kind)} | {n} |')
        lines.append('')

    checks = [c for c in logs if c.get('check')]
    if checks:
        pages = sorted({c['page'] for c in checks if c.get('page')})
        ptxt = '、'.join(f'第 {p} 页' for p in pages) if pages else '相应页面'
        lines.append(f'**建议抽查**：文档中的图表 / SmartArt 已随主题换色，'
                     f'请打开 {ptxt} 目视确认效果。')
        lines.append('')

    # ================= 二、专业统计 =================
    lines.append('## 二、专业统计')
    lines.append('')

    # 映射表
    lines.append('### 主题色映射（旧 → 新）')
    lines.append('')
    for theme_part, cfg in themes_cfg.items():
        lines.append(f'#### `{theme_part}`')
        lines.append('')
        lines.append('| 着色 | 旧色 | 新色 |')
        lines.append('|---|---|---|')
        old = theme_old.get(theme_part, {})
        for i in range(6):
            name = f'accent{i + 1}'
            ov, nv = old.get(name, '—'), cfg['accents'][i]
            lines.append(f'| {name} | {ov} | {nv} |')
        lines.append('')

    # 规则统计
    lines.append('### 变更统计（按规则）')
    lines.append('')
    cnt = Counter((c['kind'], c['rule']) for c in logs)
    lines.append('| 类型 | 规则 | 数量 |')
    lines.append('|---|---|---|')
    for (kind, rule), n in sorted(cnt.items(), key=lambda kv: -kv[1]):
        lines.append(f'| {kind} | {rule} | {n} |')
    lines.append('')

    # 需人工抽查
    if checks:
        lines.append('### 需人工抽查（图表 / SmartArt，部件级）')
        lines.append('')
        for c in checks:
            lines.append(f"- `{c['part']}`：{c['old']} → {c['new']}")
        lines.append('')

    if kept:
        lines.append(f'> 保留黑/白/灰未改动的元素共 {kept} 处（符合规则四.6）。')
    return '\n'.join(lines)
