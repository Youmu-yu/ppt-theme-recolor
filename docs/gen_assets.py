# -*- coding: utf-8 -*-
"""生成 README 展示图：效果对比 + 工作流程 + 社交预览封面。"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
os.makedirs(OUT, exist_ok=True)
FONT_B = r'C:\Windows\Fonts\msyhbd.ttc'
FONT_R = r'C:\Windows\Fonts\msyh.ttc'

def F(bold, size):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)

def hx(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def swatch(dr, x, y, c, w=110, h=64):
    dr.rounded_rectangle((x, y, x+w, y+h), radius=10, fill=hx(c))
    if c.upper() == '#FFFFFF':
        dr.rounded_rectangle((x, y, x+w, y+h), radius=10, outline=(213, 220, 226), width=2)

# ---------------------------------------------------------------- 效果对比图
W, H = 1200, 760
img = Image.new('RGB', (W, H), (255, 255, 255))
dr = ImageDraw.Draw(img)
dr.text((50, 30), '真实案例：27 页年度工作汇报 PPT（2 套主题 · 403 处改动 · 校验零错误）',
        font=F(True, 34), fill=(30, 40, 50))

rows = [
    ('主题一 · 24 页（正文页）', ['#C00000', '#E9C065'], ['#39A9DF', '#E6B533'], '红色喜庆风 → 清爽蓝金'),
    ('主题二 · 3 页（过渡页）', ['#1436DE', '#07A7E7'], ['#39A9DF', '#328DCB'], '错开取色，两套主题各换各的'),
]
y = 110
for title, old, new, note in rows:
    dr.text((50, y), title, font=F(True, 28), fill=(30, 40, 50))
    x = 50
    for c in old:
        swatch(dr, x, y+42, c); x += 130
    dr.polygon([(x+10, y+64), (x+10, y+88), (x+46, y+76)], fill=(176, 190, 201))
    x += 70
    for c in new:
        swatch(dr, x, y+42, c); x += 130
    dr.text((x+20, y+60), note, font=F(False, 22), fill=(120, 133, 145))
    y += 150

dr.line((50, y+10, 1150, y+10), fill=(230, 234, 238), width=2)
y += 40
dr.text((50, y), '零误伤：图片/纹理填充、无填充形状、黑白灰、超链接保持原样',
        font=F(True, 26), fill=(30, 40, 50))
items = [('图片纹理形状', 10, '个逐字节原样'), ('黑白灰元素', 74, '处保留未动'), ('页面新色分布', 27, '页校验通过')]
x = 50
for name, num, note in items:
    dr.rounded_rectangle((x, y+50, x+350, y+180), radius=14, outline=(230, 234, 238), width=2)
    dr.text((x+30, y+68), str(num), font=F(True, 44), fill=(50, 141, 203))
    dr.text((x+108, y+80), name, font=F(True, 24), fill=(30, 40, 50))
    dr.text((x+30, y+132), note, font=F(False, 20), fill=(120, 133, 145))
    x += 380
img.save(os.path.join(OUT, 'showcase.png'))
print('showcase.png')

# ---------------------------------------------------------------- 工作流程图
W, H = 1200, 300
img = Image.new('RGB', (W, H), (255, 255, 255))
dr = ImageDraw.Draw(img)
dr.text((50, 24), '四步完成换色', font=F(True, 32), fill=(30, 40, 50))
steps = [('① 检测', '识别几套主题色\n及各套使用页面'),
         ('② 取色', '首页自动取色\n或指定配色方案'),
         ('③ 确认', '色卡展示推荐色\n确认后才动手'),
         ('④ 应用', '全文档联动换色\n输出报告与示意图')]
x = 50
for title, desc in steps:
    dr.rounded_rectangle((x, 90, x+250, 240), radius=16, fill=(240, 247, 252))
    dr.text((x+24, 108), title, font=F(True, 28), fill=(21, 101, 192))
    for i, line in enumerate(desc.split('\n')):
        dr.text((x+24, 152 + i*30), line, font=F(False, 20), fill=(90, 107, 122))
    if x < 900:
        dr.polygon([(x+262, 145), (x+262, 185), (x+300, 165)], fill=(176, 190, 201))
    x += 310
img.save(os.path.join(OUT, 'workflow.png'))
print('workflow.png')

# ---------------------------------------------------------------- 社交预览封面 1280x640
W, H = 1280, 640
img = Image.new('RGB', (W, H))
dr = ImageDraw.Draw(img)
c1, c2 = hx('#0E2A47'), hx('#328DCB')
for y in range(H):
    t = y / H
    dr.line([(0, y), (W, y)], fill=tuple(int(c1[i] + (c2[i]-c1[i]) * t) for i in range(3)))
dr.text((70, 150), 'PPT Theme Recolor', font=F(True, 88), fill=(255, 255, 255))
dr.text((74, 270), 'PPT 一键换色 · 看首页，换全篇', font=F(True, 46), fill=hx('#D8ECF8'))
dr.text((74, 360), 'Auto-extract palette from the first page · Multi-theme · Zero damage to pictures',
        font=F(False, 28), fill=hx('#A8CDE4'))
x = 74
for c in ('#C00000', '#E9C065', '#1436DE'):
    swatch(dr, x, 440, c, 90, 52); x += 110
dr.polygon([(x+6, 452), (x+6, 480), (x+40, 466)], fill=(216, 236, 248))
x += 66
for c in ('#39A9DF', '#E6B533', '#328DCB'):
    swatch(dr, x, 440, c, 90, 52); x += 110
dr.text((74, 540), 'github.com/Youmu-yu/ppt-theme-recolor', font=F(False, 26), fill=hx('#D8ECF8'))
img.save(os.path.join(OUT, 'social-preview.png'))
print('social-preview.png')
