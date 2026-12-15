"""首页取色：把首页当完整图做占比统计 + 色卡图生成。

权重模型（无渲染器环境下的近似渲染）：
- 图片像素：真实像素计数（alpha>128，16 级量化）；
- 纯色/渐变填充：按形状面积加权（EMU²/10000）；
- 文字/线条等其余颜色引用：每处 100 单位；
- 统计链：slide → layout → master（首页真正看到的背景图/装饰都在这里面）；
- 排名前把 ΔE<15 的近色 bin 合并（防止同一色系被量化拆散）；
- 排除近白（亮度>0.9）。

若环境有 LibreOffice，优先直接渲染首页为图再统计。
"""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import mapping as M
from ooxml import Package, localname, qn, read_rels, resolve_target, slide_order
from recolor import collect_shapes, resolve_clr
from theme_inspect import PRST_COLORS

TEXT_LIKE_WEIGHT = 100
# 面积换算：1 单位 ≈ 960×540 渲染下的 1 像素（整页形状 ≈ 52 万单位，与图片缩略像素同量级）
AREA_UNIT = 160_000_000  # EMU²


def render_first_slide(pkg: Package, workdir: str) -> str | None:
    """尝试用 LibreOffice 把首页渲染为 PNG，返回路径或 None。"""
    exe = shutil.which('soffice') or shutil.which('libreoffice')
    if not exe:
        return None
    try:
        r = subprocess.run(
            [exe, '--headless', '--convert-to', 'png', '--outdir', workdir, pkg.path],
            capture_output=True, timeout=180)
        png = Path(workdir) / (Path(pkg.path).stem + '.png')
        if r.returncode == 0 and png.exists():
            return str(png)
    except Exception:  # noqa: BLE001
        pass
    return None


def chain_parts(pkg: Package, slide_part: str) -> list[str]:
    """slide → layout → master 链上的部件（去重，保持顺序）。"""
    parts = [slide_part]
    layout = None
    for rel in read_rels(pkg, slide_part):
        if rel['type'].endswith('/slideLayout'):
            layout = resolve_target(slide_part, rel['target'])
    if layout and pkg.has(layout):
        parts.append(layout)
        for rel in read_rels(pkg, layout):
            if rel['type'].endswith('/slideMaster'):
                master = resolve_target(layout, rel['target'])
                if pkg.has(master):
                    parts.append(master)
    return parts


def _pixel_hist(img: Image.Image) -> dict[str, float]:
    """图片像素直方图（16 级量化，忽略透明），返回 {bin_hex: 像素数}。"""
    im = img.convert('RGBA')
    im.thumbnail((1000, 1000))
    px = im.load()
    counts: dict[str, float] = {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a <= 128:
                continue
            key = M.rgb_to_hex((round(r / 16) * 16, round(g / 16) * 16, round(b / 16) * 16))
            counts[key] = counts.get(key, 0) + 1
    return counts


def _add(counts: dict[str, float], hexcol: str, w: float):
    try:
        key = M.normalize_hex(hexcol)
    except (ValueError, AttributeError):
        return
    counts[key] = counts.get(key, 0) + w


def histogram_fallback(pkg: Package, slide_part: str, theme_colors: dict) -> dict[str, float]:
    """降级途径：链上所有部件的颜色按权重统计 + 链上图片真实像素。"""
    from lxml import etree
    counts: dict[str, float] = {}
    seen_images: set[str] = set()
    for part in chain_parts(pkg, slide_part):
        root = etree.fromstring(pkg.get(part))
        # 形状填充：面积加权
        spTree = root.find(qn('p:cSld') + '/' + qn('p:spTree'))
        if spTree is not None:
            for _top, _left, el in collect_shapes(spTree):
                ln = localname(el)
                spPr = el.find(qn('p:spPr')) if ln in ('sp', 'cxnSp', 'pic') else None
                if spPr is None:
                    continue
                ext = None
                xfrm = spPr.find(qn('a:xfrm'))
                if xfrm is not None:
                    ext = xfrm.find(qn('a:ext'))
                area = (int(ext.get('cx', 0)) * int(ext.get('cy', 0)) / AREA_UNIT
                        if ext is not None else TEXT_LIKE_WEIGHT)
                if spPr.find(qn('a:blipFill')) is not None:
                    continue  # 图片填充走像素途径
                sf = spPr.find(qn('a:solidFill'))
                if sf is not None and len(sf):
                    h = resolve_clr(sf[0], theme_colors)
                    if h:
                        _add(counts, h, area)
                    continue
                gf = spPr.find(qn('a:gradFill'))
                if gf is not None:
                    stops = [gs for gs in gf.iter(qn('a:gs')) if len(gs)]
                    for gs in stops:
                        h = resolve_clr(gs[0], theme_colors)
                        if h:
                            _add(counts, h, area / max(1, len(stops)))
                    continue
        # 文字/线条/其余颜色引用：固定小权重
        for el in root.iter():
            ln = localname(el)
            h = None
            if ln == 'srgbClr':
                h = el.get('val')
            elif ln == 'sysClr':
                h = el.get('lastClr')
            elif ln == 'prstClr':
                h = PRST_COLORS.get(el.get('val'))
            elif ln == 'schemeClr':
                name = el.get('val')
                name = {'tx1': 'dk1', 'bg1': 'lt1', 'tx2': 'dk2', 'bg2': 'lt2'}.get(name, name)
                h = (theme_colors.get(name) or '').lstrip('#') or None
            if h:
                _add(counts, h, TEXT_LIKE_WEIGHT)
        # 链上图片：真实像素
        for rel in read_rels(pkg, part):
            if not rel['type'].endswith('/image'):
                continue
            media = resolve_target(part, rel['target'])
            if media in seen_images or not pkg.has(media):
                continue
            seen_images.add(media)
            try:
                img = Image.open(io.BytesIO(pkg.get(media)))
                for k, v in _pixel_hist(img).items():
                    counts[k] = counts.get(k, 0) + v
            except Exception:  # noqa: BLE001
                continue
    return counts


def merge_near_colors(counts: dict[str, float], tolerance: float = 15.0) -> list[tuple[str, float]]:
    """把 ΔE<容差的近色 bin 合并（按量加权平均），返回 [(hex, count)] 降序。"""
    groups: list[dict] = []  # {'hex': avg, 'count': n}
    for hexcol, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        for g in groups:
            if M.ciede2000(hexcol, g['hex']) < tolerance:
                total = g['count'] + n
                r1, g1, b1 = M.hex_to_rgb(g['hex'])
                r2, g2, b2 = M.hex_to_rgb(hexcol)
                g['hex'] = M.rgb_to_hex(((r1 * g['count'] + r2 * n) / total,
                                         (g1 * g['count'] + g2 * n) / total,
                                         (b1 * g['count'] + b2 * n) / total))
                g['count'] = total
                break
        else:
            groups.append({'hex': hexcol, 'count': n})
    return sorted([(g['hex'], g['count']) for g in groups], key=lambda kv: -kv[1])


def readability_adjust(c: str) -> tuple[str, bool]:
    """可读性校正：亮度落在 0.30–0.70 之外的颜色（过浅/过深），
    推荐同色相的可读变体（浅色压到 0.55，深色提到 0.40），饱和度保底 0.30。
    返回 (推荐色, 是否调整过)。"""
    h, l, s = M.hex_to_hls(c)
    if 0.30 <= l <= 0.70:
        return M.normalize_hex(c), False
    target = 0.55 if l > 0.70 else 0.40
    return M.hls_to_hex(h, target, max(s, 0.30)), True


def pick_top_colors(merged: list[tuple[str, float]], n: int,
                    adjust: bool = True) -> list[dict]:
    """取前 N（排除近白），返回 [{hex, share, neutral, original, adjusted}]。

    hex 为推荐色（默认做可读性校正）；original 为占比原色；adjusted 标记是否校正。"""
    total = sum(c for _, c in merged) or 1
    out = []
    for hexcol, cnt in merged:
        if M.is_near_white(hexcol):
            continue
        _, l, s = M.hex_to_hls(hexcol)
        rec, flag = readability_adjust(hexcol) if adjust else (M.normalize_hex(hexcol), False)
        out.append({
            'hex': rec,
            'share': round(cnt / total, 4),
            'neutral': s < 0.12 or l < 0.08,
            'original': M.normalize_hex(hexcol),
            'adjusted': flag,
        })
        if len(out) >= n:
            break
    return out


def extract(pkg: Package, n: int, workdir: str | None = None) -> dict:
    """主入口。返回 {colors:[...], method:'render'|'fallback'}。"""
    workdir = workdir or tempfile.mkdtemp(prefix='ppt_recolor_')
    slide_part = slide_order(pkg)[0]

    png = render_first_slide(pkg, workdir)
    if png:
        counts = _pixel_hist(Image.open(png))
        method = 'render'
    else:
        theme_colors: dict[str, str] = {}
        from theme_inspect import inspect as _inspect
        info = _inspect(pkg)
        for sl in info['slides']:
            if sl['part'] == slide_part and sl['theme']:
                for t in info['themes']:
                    if t['theme'] == sl['theme']:
                        theme_colors = t['colors']
        counts = histogram_fallback(pkg, slide_part, theme_colors)
        method = 'fallback'
    return {'colors': pick_top_colors(merge_near_colors(counts), n), 'method': method}


def make_swatch(colors: list[dict], out_path: str, title: str = '') -> str:
    """生成色卡 PNG：色块 + 色值 + 占比，黑/中性灰色块加边框提示。"""
    w, h = 260 * len(colors), 200
    img = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc', 16)
    except Exception:  # noqa: BLE001
        font = ImageFont.load_default()
    for i, c in enumerate(colors):
        x0 = i * 260 + 10
        d.rectangle([x0, 10, x0 + 240, 120], fill=M.hex_to_rgb(c['hex']),
                    outline='#333333' if c.get('neutral') else None, width=3)
        if c.get('adjusted'):
            d.text((x0, 135), f"占比原色 {c['original']}", fill='#555555', font=font)
            d.text((x0, 158), f"推荐 {c['hex']}（可读性调整）", fill='black', font=font)
        else:
            label = f"{c['hex']}  {c.get('share', 0) * 100:.1f}%"
            if c.get('neutral'):
                label += '  (中性色)'
            d.text((x0, 135), label, fill='black', font=font)
    if title:
        d.text((10, 175), title, fill='black', font=font)
    img.save(out_path)
    return out_path
