# ppt-theme-recolor · PPT 一键换色

不改版式、不重排版，把整份 PPT 的主题色一次换掉。直接改 `.pptx` 文件内部的主题与形状颜色，输出新文件 + 变更报告 + 前后对比示意图，全程可审计、可回退。

![效果展示](assets/showcase.png)

## 功能

- **首页自动取色**：读取第一页的颜色风格统计主色（形状、文字、图片像素均参与，排除近白底色），并做文字可读性校正后给出推荐色卡；也可以直接指定 2–6 个颜色按顺序循环
- **多主题检测**：自动列出文档中每套主题色及其使用页面，可选择统一为一套或分别换装
- **主题色写入**：对应 PPT「设计 → 颜色 → 自定义颜色」修改着色 1–6；文字/背景、超链接默认不动
- **全要素联动换色**：纯色/实线按阅读顺序循环分配；渐变保留角度、透明度与相对深浅规律只换色相；图案按规律映射；彩色阴影换同着色深色；使用旧主题色的文字联动换色；形状换深色后文字自动反白；表格整行单色保持单色；页面背景、图表、SmartArt 同步处理
- **永不误伤**：图片/纹理填充、无填充形状、黑白灰元素保持原样
- **交付物**：新 `.pptx`（默认与原文件同目录）、图文变更报告（含配色变化图 + 人话总结 + 专业统计）、逐条 JSON 明细日志；校验不通过不交付

![工作流程](assets/workflow.png)

## 环境

- Python 3.10+
- 依赖：`python-pptx`、`lxml`、`Pillow`

```bash
pip install python-pptx lxml pillow
```

## 使用

```bash
# 1. 检测文档中有几套主题色、各套用在哪些页面
python scripts/recolor_cli.py inspect 输入.pptx --json inspect.json

# 2. 从第一页自动取色（输出推荐色值并生成色卡图片）
python scripts/recolor_cli.py extract 输入.pptx --count 4 --swatch 色卡.png

# 3. 按确认后的方案应用换色（output 可省略，默认 原名_换色.pptx 与原文件同目录）
python scripts/recolor_cli.py apply 输入.pptx --config 方案.json --report 报告.md

# 4. 生成换色后示意预览图
python scripts/recolor_cli.py preview 输出.pptx --pages 1 7 --out preview_p
```

配置文件示例见 [examples/example.config.json](examples/example.config.json)；`accents` 为着色 1–6（按方案循环），`overrides` 可指定 dk1/lt1/dk2/lt2，`slide_theme` 把页面号映射到主题以实现多套主题分别换装。

## 规则要点

详见 [docs/需求与规则.md](docs/需求与规则.md)（中文 + English 双语），是 Skill 全部行为规则的唯一依据。核心原则：取色以第一页为准且必须经确认；渐变深浅按相对关系重放；图片/纹理填充永不替换；黑白灰与超链接默认不动；输出为新文件，原文件不动。

## 局限

- 无 Office 环境下无法像素级渲染验收，预览为示意图；最终观感请以 PowerPoint / WPS 打开为准
- 部分文档预览面板会把"形状+图片填充"渲染为色块，属预览器降级显示，文件本身正确

## 测试

```bash
python tests/make_test_pptx.py /tmp/test.pptx
```

## License

[MIT](LICENSE)

---

# ppt-theme-recolor · One-Click PPT Theme Recolor (English)

Recolor the whole presentation without touching the layout. The tool edits theme and shape colors directly inside the `.pptx`, and produces a new file + a change report + before/after schematics — fully auditable and reversible.

![Showcase](assets/showcase-en.png)

## Features

- **Auto-extract from the first page**: reads the first page's color style, counts shapes/text/picture pixels (near-white excluded), applies readability-aware recommendations, and shows a swatch card — or provide your own 2–6 colors to cycle through
- **Multi-theme detection**: lists every theme color set and the pages using it; unify into one set or recolor each separately
- **Theme editing**: equivalent to Design → Colors → Customize Colors for accents 1–6; text/background colors and hyperlinks untouched by default
- **Linked recoloring everywhere**: solid fills/lines cycle in reading order; gradients keep angle/transparency and replay their relative light-to-dark pattern with the new hue; patterns map by rule; colored shadows become darker tints of their accent; text using old theme colors follows; text on dark fills auto-turns white; uniformly filled table rows stay uniform; backgrounds, charts and SmartArt are handled too
- **Zero collateral damage**: picture/texture fills, unfilled shapes and neutrals stay exactly as they were
- **Deliverables**: a new `.pptx` (by default next to the original), a visual change report (palette image + plain summary + professional stats), and a per-item JSON log; nothing ships if validation fails

![Workflow](assets/workflow.png)

## Requirements

- Python 3.10+
- Dependencies: `python-pptx`, `lxml`, `Pillow`

```bash
pip install python-pptx lxml pillow
```

## Usage

```bash
# 1. Detect theme sets and their pages
python scripts/recolor_cli.py inspect input.pptx --json inspect.json

# 2. Auto-extract colors from the first page (prints ranked colors, saves a swatch card)
python scripts/recolor_cli.py extract input.pptx --count 4 --swatch swatch.png

# 3. Apply the confirmed palette (output optional; defaults to input-dir/original-recolored.pptx)
python scripts/recolor_cli.py apply input.pptx --config config.json --report report.md

# 4. Render schematic previews of chosen pages
python scripts/recolor_cli.py preview output.pptx --pages 1 7 --out preview_p
```

See [examples/example.config.json](examples/example.config.json); `accents` are accents 1–6 (cycled), `overrides` may set dk1/lt1/dk2/lt2, and `slide_theme` maps page numbers to theme parts for per-set recoloring.

## Rules

See [docs/需求与规则.md](docs/需求与规则.md) (Chinese + English) — the single source of truth for all behavior. Key principles: extraction is based on the first page and must be confirmed; gradient depth is replayed as a relative pattern; picture/texture fills are never replaced; neutrals and hyperlinks stay untouched; output is a new file and the original never changes.

## Limitations

- Without Office installed, verification is schematic rather than pixel-perfect; always confirm the final look in PowerPoint / WPS
- Some preview panels render picture-filled shapes as solid color blocks — a renderer fallback, not a file problem

## Tests

```bash
python tests/make_test_pptx.py /tmp/test.pptx
```

## License

[MIT](LICENSE)
