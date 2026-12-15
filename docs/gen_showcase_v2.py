# -*- coding: utf-8 -*-
"""候选展示图 v2：按用户提供的介绍文案结构生成（预览用，不覆盖正式文件）。"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
FONT_B = r'C:\Windows\Fonts\msyhbd.ttc'
FONT_R = r'C:\Windows\Fonts\msyh.ttc'

def F(bold, size):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)

def hx(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

W = 1200
H = 1300
img = Image.new('RGB', (W, H))
dr = ImageDraw.Draw(img)
c1, c2 = hx('#0E2A47'), hx('#2E7CB8')
for y in range(H):
    t = y / H
    dr.line([(0, y), (W, y)], fill=tuple(int(c1[i] + (c2[i]-c1[i]) * t) for i in range(3)))

M = 70
dr.text((M, 56), 'PPT 一键换色', font=F(True, 76), fill=(255, 255, 255))
dr.text((M+2, 150), '全 PPT 颜色自动换', font=F(True, 44), fill=hx('#FFD97A'))
lead = ['不用琢磨配色：读取第一页的颜色风格自动取色，',
        '一次换掉整份文档所有页面的主题色，几十页 PPT 一分钟变装完成。',
        '想用自己的配色？直接告诉它要什么颜色，同样一键全篇更换。']
y = 232
for line in lead:
    dr.text((M, y), line, font=F(False, 30), fill=hx('#EAF4FB'))
    y += 44

# 换色示意色带
y += 16
dr.text((M, y), '换色示意', font=F(True, 26), fill=hx('#9FC6E0'))
y += 42
x = M
for c in ('#C00000', '#E9C065', '#8B0000'):
    dr.rounded_rectangle((x, y, x+96, y+52), radius=9, fill=hx(c)); x += 116
dr.polygon([(x+8, y+14), (x+8, y+38), (x+38, y+26)], fill=hx('#D8ECF8'))
x += 60
for c in ('#39A9DF', '#E6B533', '#328DCB'):
    dr.rounded_rectangle((x, y, x+96, y+52), radius=9, fill=hx(c)); x += 116
dr.text((x+16, y+10), '旧配色 → 新主题色', font=F(False, 24), fill=hx('#EAF4FB'))

# 白色卡片：换色细到什么程度
card_y = y + 100
points = [
    ('智能取色', '自动给出带色块的推荐色卡；取色偏浅会推荐更好读的同色系深色，你点头后才动手'),
    ('多套主题', '一份 PPT 里有几套主题色都能识别，可统一成一套，也可以各换各的'),
    ('规律保留', '形状、渐变、阴影、表格、文字全部联动：渐变深浅关系不变，形状换深色后文字自动反白'),
    ('零误伤', '图片和纹理填充原样保留，黑白灰、超链接不动'),
    ('可追溯', '原 PPT 原封不动，旁边生成新文件和图文变更报告，每处改动一目了然'),
]
# 先计算内容总高
row_hs = []
for title, desc in points:
    lines = 1
    line = ''
    for ch in desc:
        line += ch
        if dr.textlength(line, font=F(False, 24)) > W - 2*M - 96:
            lines += 1
            line = ''
    row_hs.append(40 + lines*34 + 18)
card_h = 30 + 50 + sum(row_hs) + 16
dr.rounded_rectangle((M-16, card_y, W-M+16, card_y+card_h), radius=22, fill=(255, 255, 255))
ty = card_y + 26
dr.text((M+10, ty), '换色细到什么程度', font=F(True, 34), fill=(30, 40, 50))
ty += 62
dot_colors = [hx('#E6B533'), hx('#39A9DF'), hx('#328DCB'), hx('#6A5ACD'), hx('#2FA37A')]
for i, ((title, desc), rh) in enumerate(zip(points, row_hs)):
    dr.ellipse((M+10, ty+6, M+34, ty+30), fill=dot_colors[i])
    dr.text((M+46, ty), title, font=F(True, 26), fill=(21, 101, 192))
    line = ''
    ly = ty + 38
    for ch in desc:
        line += ch
        if dr.textlength(line, font=F(False, 24)) > W - 2*M - 96:
            dr.text((M+46, ly), line, font=F(False, 24), fill=(90, 107, 122))
            ly += 34
            line = ''
    if line:
        dr.text((M+46, ly), line, font=F(False, 24), fill=(90, 107, 122))
    ty += rh

# 底部：怎么用
ty = card_y + card_h + 36
dr.text((M, ty), '怎么用', font=F(True, 32), fill=(255, 255, 255))
dr.rounded_rectangle((M, ty+50, W-M, ty+120), radius=16, fill=(255, 255, 255))
dr.text((M+30, ty+68), '把 PPT 发给 Agent，说一句"帮我换主题色"——先看检测结果和推荐色卡，确认后执行。',
        font=F(False, 26), fill=(30, 40, 50))

out = os.path.join(OUT, 'showcase_v2_preview.png')
img.save(out)
print(out)
