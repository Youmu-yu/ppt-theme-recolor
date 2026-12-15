"""PPT 一键换色 — 命令行入口。

子命令：
  inspect  检测多主题分组与旧色值
  extract  首页取色（--count N），生成色卡 PNG
  apply    按 JSON 配置执行换色（--config cfg.json --report out.md）
  preview  生成指定页示意图（改色前后对比用）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ooxml import Package
from theme_inspect import format_inspection, inspect


def cmd_inspect(args):
    pkg = Package(args.input)
    result = inspect(pkg)
    text = format_inspection(result)
    print(text)
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                   encoding='utf-8')
    return 0


def cmd_extract(args):
    from color_extract import extract, make_swatch
    pkg = Package(args.input)
    result = extract(pkg, args.count)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f'取色途径：{"LibreOffice 渲染" if result["method"] == "render" else "降级（XML+图片像素统计）"}',
          file=sys.stderr)
    if args.swatch:
        make_swatch(result['colors'], args.swatch,
                    title=f'首页占比前 {args.count} 名（已排除近白底）')
        print(f'色卡已保存：{args.swatch}', file=sys.stderr)
    return 0


def cmd_apply(args):
    from apply import run_apply
    from report import build_report
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    # 未指定 output 时默认：原文件同目录，原名_换色.pptx
    if not config.get('output'):
        src = Path(args.input)
        config['output'] = str(src.with_name(src.stem + '_换色.pptx'))
    pkg = Package(args.input)
    result = run_apply(pkg, config)
    print(json.dumps({k: v for k, v in result.items() if k != 'logs'},
                     ensure_ascii=False, indent=2))
    Path(args.config + '.log.json').write_text(
        json.dumps(result['logs'], ensure_ascii=False, indent=2), encoding='utf-8')
    # 未指定 --report 时默认：新文件同目录，原名_变更报告.md
    report_path = args.report or str(
        Path(config['output']).with_name(Path(config['output']).stem + '_变更报告.md'))
    img_name = None
    try:
        img_path = str(Path(report_path).with_suffix('')) + '_色板.png'
        from report import build_palette_image
        build_palette_image(result, img_path)
        img_name = os.path.basename(img_path)
    except Exception as e:
        print(f'配色图生成失败（不影响报告）：{e}', file=sys.stderr)
    Path(report_path).write_text(build_report(result, img_name), encoding='utf-8')
    print(f'报告已保存：{report_path}', file=sys.stderr)
    return 1 if result['validation_errors'] else 0


def cmd_preview(args):
    from preview import render_slide
    pkg = Package(args.input)
    for page in args.pages:
        out = args.out or str(Path(args.input).with_suffix(''))
        out = f'{out}_p{page}.png'
        render_slide(pkg, page, out)
        print(f'示意图已保存：{out}', file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(description='PPT 一键换色')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('inspect')
    p.add_argument('input')
    p.add_argument('--json')
    p.set_defaults(fn=cmd_inspect)

    p = sub.add_parser('extract')
    p.add_argument('input')
    p.add_argument('--count', type=int, default=2)
    p.add_argument('--swatch')
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser('apply')
    p.add_argument('input')
    p.add_argument('--config', required=True)
    p.add_argument('--report')
    p.set_defaults(fn=cmd_apply)

    p = sub.add_parser('preview')
    p.add_argument('input')
    p.add_argument('--pages', type=int, nargs='+', required=True)
    p.add_argument('--out')
    p.set_defaults(fn=cmd_preview)

    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == '__main__':
    main()
