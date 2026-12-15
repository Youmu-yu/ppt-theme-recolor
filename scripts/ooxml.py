"""OOXML 包读写与公共解析层。

原则：手术式改写——只替换被修改的部件字节，其余逐字节原样拷贝。
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from lxml import etree

NS = {
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
    'dgm': 'http://schemas.openxmlformats.org/drawingml/2006/diagram',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
}
for _k, _v in list(NS.items()):
    if _k != 'rel':
        etree.register_namespace(_k, _v)

XML_DECL = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'

PART_SLIDE = re.compile(r'^ppt/slides/slide\d+\.xml$')
PART_MASTER = re.compile(r'^ppt/slideMasters/slideMaster\d+\.xml$')
PART_LAYOUT = re.compile(r'^ppt/slideLayouts/slideLayout\d+\.xml$')
PART_THEME = re.compile(r'^ppt/theme/theme\d+\.xml$')
PART_CHART = re.compile(r'^ppt/charts/chart\d+\.xml$')
PART_DIAGRAM = re.compile(r'^ppt/diagrams/.*\.xml$')


def qn(tag: str) -> str:
    prefix, local = tag.split(':', 1)
    return '{%s}%s' % (NS[prefix], local)


def localname(el) -> str:
    return etree.QName(el).localname


def parse_xml(data: bytes):
    return etree.fromstring(data)


def tostring(root) -> bytes:
    return XML_DECL + etree.tostring(root, xml_declaration=False, encoding='UTF-8')


class Package:
    """PPTX 包：parts 为 {部件名: bytes}，modified 为待覆盖的新内容。"""

    def __init__(self, path: str):
        self.path = path
        self.parts: dict[str, bytes] = {}
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                self.parts[name] = z.read(name)
        self.modified: dict[str, bytes] = {}

    def has(self, name: str) -> bool:
        return name in self.parts

    def get(self, name: str) -> bytes:
        return self.parts[name]

    def xml(self, name: str):
        return parse_xml(self.parts[name])

    def set(self, name: str, root) -> None:
        self.modified[name] = tostring(root)

    def set_bytes(self, name: str, data: bytes) -> None:
        self.modified[name] = data

    def names(self, pattern) -> list[str]:
        return sorted(n for n in self.parts if pattern.match(n))

    def save(self, out_path: str) -> None:
        """按原包条目顺序写出，未修改的部件字节不动。"""
        with zipfile.ZipFile(self.path) as zin, \
                zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = self.modified.get(item.filename)
                if data is None:
                    data = zin.read(item.filename)
                zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = item.external_attr
                zout.writestr(zi, data)


def rels_name(part_name: str) -> str:
    """ppt/slides/slide1.xml -> ppt/slides/_rels/slide1.xml.rels"""
    d, b = posixpath.split(part_name)
    return posixpath.join(d, '_rels', b + '.rels')


def read_rels(pkg: Package, part_name: str) -> list[dict]:
    """返回 [{id, type, target}]，target 为相对部件路径。"""
    rn = rels_name(part_name)
    if not pkg.has(rn):
        return []
    root = pkg.xml(rn)
    out = []
    for rel in root.findall(qn('rel:Relationship')):
        out.append({
            'id': rel.get('Id'),
            'type': rel.get('Type'),
            'target': rel.get('Target'),
        })
    return out


def resolve_target(part_name: str, target: str) -> str:
    """把 rels 里的相对 target 解析为包内绝对部件路径。"""
    if target.startswith('/'):
        return target.lstrip('/')
    base = posixpath.dirname(part_name)
    return posixpath.normpath(posixpath.join(base, target))


def slide_order(pkg: Package) -> list[str]:
    """按演示文稿页面顺序返回 slide 部件名列表。"""
    root = pkg.xml('ppt/presentation.xml')
    rels = {r['id']: resolve_target('ppt/presentation.xml', r['target'])
            for r in read_rels(pkg, 'ppt/presentation.xml')}
    order = []
    for sid in root.iter(qn('p:sldId')):
        rid = sid.get(qn('r:id'))
        if rid in rels:
            order.append(rels[rid])
    return order


def slide_size(pkg: Package) -> tuple[int, int]:
    root = pkg.xml('ppt/presentation.xml')
    sldSz = root.find(qn('p:sldSz'))
    if sldSz is None:
        return 12192000, 6858000
    return int(sldSz.get('cx')), int(sldSz.get('cy'))


def validate_package(path: str) -> list[str]:
    """校验所有 XML 部件可解析。返回错误列表（空 = 通过）。"""
    errors = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith('.xml') or name.endswith('.rels'):
                try:
                    etree.fromstring(z.read(name))
                except Exception as e:  # noqa: BLE001
                    errors.append(f'{name}: {e}')
    try:
        import pptx
        pptx.Presentation(path)
    except ImportError:
        pass
    except Exception as e:  # noqa: BLE001
        errors.append(f'python-pptx 打开失败: {e}')
    return errors
