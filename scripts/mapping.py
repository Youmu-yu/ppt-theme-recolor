"""颜色工具：转换、感知判断、CIEDE2000、明暗/混合/深浅序列。

所有颜色以 '#RRGGBB' 字符串表示（接受不带 # 的输入，内部统一带 #）。
"""
from __future__ import annotations

import colorsys
import math


# ---------------------------------------------------------------- 基础转换

def normalize_hex(c: str) -> str:
    c = c.strip().lstrip('#').upper()
    if len(c) == 3:
        c = ''.join(ch * 2 for ch in c)
    if len(c) != 6:
        raise ValueError(f'非法颜色值: {c!r}')
    return '#' + c


def hex_to_rgb(c: str) -> tuple[int, int, int]:
    c = normalize_hex(c)
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def rgb_to_hex(rgb) -> str:
    return '#%02X%02X%02X' % tuple(max(0, min(255, round(v))) for v in rgb)


def hex_to_hls(c: str) -> tuple[float, float, float]:
    """返回 (h, l, s)，均为 0~1。"""
    r, g, b = (v / 255 for v in hex_to_rgb(c))
    return colorsys.rgb_to_hls(r, g, b)


def hls_to_hex(h: float, l: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return rgb_to_hex((r * 255, g * 255, b * 255))


# ---------------------------------------------------------------- 感知判断

def rel_luminance(c: str) -> float:
    """WCAG 相对亮度 0~1。"""
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(c)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def is_near_white(c: str) -> bool:
    return rel_luminance(c) > 0.90


def is_neutral(c: str) -> bool:
    """黑/白/灰：饱和度 < 0.12 或亮度 < 0.08（含近黑）。"""
    _, l, s = hex_to_hls(c)
    return s < 0.12 or l < 0.08


def is_near_black(c: str) -> bool:
    return rel_luminance(c) < 0.25


# ---------------------------------------------------------------- CIEDE2000

def _lab(c: str) -> tuple[float, float, float]:
    r, g, b = (v / 255 for v in hex_to_rgb(c))
    def lin(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    x = (0.4124 * lin(r) + 0.3576 * lin(g) + 0.1805 * lin(b)) / 0.95047
    y = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    z = (0.0193 * lin(r) + 0.1192 * lin(g) + 0.9505 * lin(b)) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def ciede2000(c1: str, c2: str) -> float:
    """CIEDE2000 色差。"""
    L1, a1, b1 = _lab(c1)
    L2, a2, b2 = _lab(c2)
    kL = kC = kH = 1.0
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cbar = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7))) if Cbar else 0.0
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if C1p else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if C2p else 0.0
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) / 2)
    Lbarp = (L1 + L2) / 2
    Cbarp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbarp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbarp = (h1p + h2p + 360) / 2
    else:
        hbarp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbarp - 30))
         + 0.24 * math.cos(math.radians(2 * hbarp))
         + 0.32 * math.cos(math.radians(3 * hbarp + 6))
         - 0.20 * math.cos(math.radians(4 * hbarp - 63)))
    dtheta = 30 * math.exp(-((hbarp - 275) / 25) ** 2)
    Rc = 2 * math.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25 ** 7)) if Cbarp else 0.0
    Sl = 1 + (0.015 * (Lbarp - 50) ** 2) / math.sqrt(20 + (Lbarp - 50) ** 2)
    Sc = 1 + 0.045 * Cbarp
    Sh = 1 + 0.015 * Cbarp * T
    Rt = -math.sin(math.radians(2 * dtheta)) * Rc
    return math.sqrt(
        (dLp / (kL * Sl)) ** 2
        + (dCp / (kC * Sc)) ** 2
        + (dHp / (kH * Sh)) ** 2
        + Rt * (dCp / (kC * Sc)) * (dHp / (kH * Sh))
    )


def nearest_palette(c: str, palette: list[str]) -> tuple[int, float]:
    """返回 (下标, ΔE)。palette 为候选颜色列表。"""
    best_i, best_d = 0, float('inf')
    for i, p in enumerate(palette):
        d = ciede2000(c, p)
        if d < best_d:
            best_i, best_d = i, d
    return best_i, best_d


# ---------------------------------------------------------------- 变换

def darker(c: str, factor: float = 0.55) -> str:
    """阴影深色版：保留色相/饱和度，亮度乘系数。"""
    h, l, s = hex_to_hls(c)
    return hls_to_hex(h, l * factor, s)


def blend_with_white(c: str, t: float = 0.55) -> str:
    """图案背景浅色：与白色按 t 比例混合。"""
    r, g, b = hex_to_rgb(c)
    return rgb_to_hex(tuple(v + (255 - v) * t for v in (r, g, b)))


def shades_of(c: str, n: int = 6) -> list[str]:
    """单主题色·深浅序列：同一色相 n 个亮度档，覆盖深→浅。

    档位围绕基础色亮度对称展开，避开过暗(<0.10)与过亮(>0.95)。
    """
    h, l, s = hex_to_hls(c)
    s = max(s, 0.15)  # 纯灰输入时给一点饱和度，避免序列全灰
    lo, hi = 0.12, 0.93
    if n == 1:
        ls = [l]
    else:
        # 围绕基础色亮度对称展开，最大跨度 0.4，不越界
        d = min(l - lo, hi - l, 0.20) if (l - lo) > 0 and (hi - l) > 0 else 0
        d = max(d, 0.05)
        ls = [min(max(l - d + 2 * d * i / (n - 1), lo), hi) for i in range(n)]
    return [hls_to_hex(h, x, s) for x in ls]


def expand_palette(colors: list[str], n: int = 6) -> list[str]:
    """把 N 个主题色按顺序循环扩展为 6 个着色。"""
    colors = [normalize_hex(c) for c in colors]
    if not colors:
        raise ValueError('配色方案为空')
    return [colors[i % len(colors)] for i in range(n)]
