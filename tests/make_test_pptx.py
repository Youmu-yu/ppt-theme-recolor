"""生成端到端测试用的 PPTX：覆盖纯色/灰/离板色/渐变/线条/阴影/文字对比/主题色引用。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from lxml import etree


def solid(shape, hexcol):
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(hexcol)
    shape.line.fill.background()
    shape.shadow.inherit = False


def add_shape(slide, x, y, w, h, hexcol=None, shape=MSO_SHAPE.RECTANGLE):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if hexcol:
        solid(sp, hexcol)
    return sp


A = '4F81BD'   # 默认主题 accent1
B = 'C0504D'   # accent2
DARK = '1F3864'


def main(out_path):
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[6])  # blank

    # 1) 两个用旧主题色的形状（写死 accent1 / accent2 色值）
    add_shape(s1, 0.5, 0.5, 2, 1, A)
    add_shape(s1, 3.0, 0.5, 2, 1, B)

    # 2) 离板彩色（应参与循环）
    add_shape(s1, 5.5, 0.5, 2, 1, 'FF0066')

    # 3) 中性灰（应保持不动）
    add_shape(s1, 0.5, 2.0, 2, 1, 'D9D9D9')

    # 4) 深色形状 + 黑色文字（对比度测试：换新色后应变白/保持）
    dark = add_shape(s1, 3.0, 2.0, 2, 1, DARK)
    tf = dark.text_frame
    tf.text = '黑字测试'
    tf.paragraphs[0].runs[0].font.color.rgb = RGBColor(0, 0, 0)
    tf.paragraphs[0].runs[0].font.size = Pt(18)

    # 5) 渐变形状（蓝 -> 白，结构保留换色）
    g = add_shape(s1, 5.5, 2.0, 2, 1, None)
    spPr = g._element.spPr
    for tag in ('a:solidFill', 'a:noFill'):
        for el in spPr.findall(f'{{http://schemas.openxmlformats.org/drawingml/2006/main}}{tag.split(":")[1]}'):
            spPr.remove(el)
    ns = 'http://schemas.openxmlformats.org/drawingml/2006/main'
    grad = etree.SubElement(spPr, f'{{{ns}}}gradFill')
    lst = etree.SubElement(grad, f'{{{ns}}}gsLst')
    for pos, col in ((0, A), (100000, 'FFFFFF')):
        gs = etree.SubElement(lst, f'{{{ns}}}gs')
        gs.set('pos', str(pos))
        c = etree.SubElement(gs, f'{{{ns}}}srgbClr')
        c.set('val', col)
    lin = etree.SubElement(grad, f'{{{ns}}}lin')
    lin.set('ang', '5400000')
    lin.set('scaled', '1')

    # 6) 纯线条形状（应随循环/同色规则）
    ln = add_shape(s1, 0.5, 3.5, 2, 1, None)
    ln.fill.background()
    ln.line.color.rgb = RGBColor.from_string('9BBB59')  # accent3
    ln.line.width = Pt(3)

    # 7) 彩色阴影（黑灰白外）
    sh = add_shape(s1, 3.0, 3.5, 2, 1, A)
    spPr = sh._element.spPr
    effectLst = spPr.find(f'{{{ns}}}effectLst')
    if effectLst is None:
        effectLst = etree.SubElement(spPr, f'{{{ns}}}effectLst')
    shd = etree.SubElement(effectLst, f'{{{ns}}}outerShdw')
    shd.set('blurRad', '40000')
    shd.set('dist', '20000')
    shd.set('dir', '5400000')
    c = etree.SubElement(shd, f'{{{ns}}}srgbClr')
    c.set('val', '7030A0')  # 紫色阴影

    # 8) schemeClr 引用主题色的文字（应映射到新 accent1）
    tb = s1.shapes.add_textbox(Inches(0.5), Inches(5.0), Inches(4), Inches(0.6))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = '主题色文字'
    rPr = r._r.get_or_add_rPr()
    sf = etree.SubElement(rPr, f'{{{ns}}}solidFill')
    sc = etree.SubElement(sf, f'{{{ns}}}schemeClr')
    sc.set('val', 'accent1')

    # 9) 第二页：一个 accent3 色 + 普通黑字 + 显式背景 + 表格
    s2 = prs.slides.add_slide(prs.slide_layouts[6])
    add_shape(s2, 0.5, 0.5, 2, 1, 'A5A5A5')
    add_shape(s2, 3.0, 0.5, 2, 1, 'FFC000')

    # 显式页面背景（accent3 色 -> 应映射）
    from pptx.oxml.ns import qn as pqn
    cSld = s2._element.find(pqn('p:cSld'))
    bg = etree.SubElement(cSld, '{http://schemas.openxmlformats.org/presentationml/2006/main}bg')
    cSld.remove(bg)
    cSld.insert(0, bg)
    bgPr = etree.SubElement(bg, '{http://schemas.openxmlformats.org/presentationml/2006/main}bgPr')
    sf = etree.SubElement(bgPr, '{http://schemas.openxmlformats.org/drawingml/2006/main}solidFill')
    c = etree.SubElement(sf, '{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr')
    c.set('val', '9BBB59')
    etree.SubElement(bgPr, '{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst')

    # 表格：表头绿色（离板 -> 循环），黑字（对比度），一个中性单元格
    gf = s2.shapes.add_table(2, 3, Inches(0.5), Inches(2.5), Inches(5), Inches(1.2))
    tbl = gf.table
    for col, txt in enumerate(('表头A', '表头B', '表头C')):
        cell = tbl.cell(0, col)
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor.from_string('92D050')
        cell.text = txt
        cell.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(0, 0, 0)
        cell.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
    tbl.cell(1, 0).text = '内容'

    prs.save(out_path)
    print('saved:', out_path)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'testdata/test.pptx')
