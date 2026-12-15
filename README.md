# ppt-theme-recolor · PPT 一键换色

不改版式、不重排版，把整份 PPT 的主题色一次换掉。

直接改 `.pptx` 文件内部的主题与形状颜色，输出新文件 + 变更报告 + 前后对比示意图，全程可审计、可回退。

## 功能

- **多主题检测**：自动列出文档中每套主题色及其使用页面，可选择统一为一套或分别换装
- **自动取色**：从第一页统计主色（形状、文字、图片像素均参与，排除近白底色），并做文字可读性校正后给出推荐色卡
- **手动配色**：也可以直接给出 2–6 个颜色，按顺序循环填入着色 1–6
- **主题色写入**：通过主题"设计 → 颜色 → 自定义颜色"的等效方式修改 accent1–6；文字/背景、超链接默认不动
- **全要素联动换色**：
  - 纯色填充 / 实线按阅读顺序循环分配着色
  - 渐变保留角度、透明度与相对深浅规律，色相换为新主题色
  - 图案填充前景/背景按规律映射，黑白灰不动
  - 阴影黑白灰不动，彩色阴影换成同着色的更深色
  - 使用旧主题色的文字自动联动；形状换深色后文字自动反白（反之亦然）
  - 表格整行单色保持单色；整页背景填充按同一规则处理
  - 图表、SmartArt 同步换色
- **永不误伤**：图片/纹理填充、无填充形状、黑白灰元素保持原样
- **交付物**：新 `.pptx`、逐处变更报告、换色前后对比示意图；校验不通过不交付

## 环境

- Python 3.10+
- 依赖：`python-pptx`、`lxml`、`Pillow`

```bash
pip install python-pptx lxml pillow
```

## 使用

四个命令覆盖完整工作流（均在仓库根目录执行）：

```bash
# 1. 检测文档中有几套主题色、各套用在哪些页面
python scripts/recolor_cli.py inspect 输入.pptx --json inspect.json

# 2. 从第一页自动取色（输出推荐色值并生成色卡图片）
python scripts/recolor_cli.py extract 输入.pptx --count 4 --swatch 色卡.png

# 3. 按确认后的方案应用换色
python scripts/recolor_cli.py apply 输入.pptx --config 方案.json --report 报告.md

# 4. 生成换色后示意预览图（无 Office 环境下目检用）
python scripts/recolor_cli.py preview 输出.pptx --pages 1 7 --out preview_p
```

配置文件示例见 [examples/example.config.json](examples/example.config.json)：

```json
{
  "output": "output/我的PPT_换色.pptx",
  "themes": {
    "ppt/theme/theme1.xml": {
      "accents": ["#39A9DF", "#E6B533", "#39A9DF", "#E6B533", "#39A9DF", "#E6B533"],
      "overrides": {}
    }
  },
  "slide_theme": {}
}
```

`accents` 为着色 1–6（按方案循环），`overrides` 可指定 dk1/lt1/dk2/lt2/hlink/folHlink，`slide_theme` 把页面号映射到主题以实现多套主题分别换装。

## 规则要点

详见 [docs/需求与规则.md](docs/需求与规则.md)（中文 + English 双语）。核心原则：

1. 取色以整份文档第一页为准；推荐色先展示、确认后才应用
2. 渐变只换色相，深浅规律按相对关系重放到新主题色
3. 图片/纹理填充永不替换；无填充不新增；黑白灰与超链接默认不动
4. 形状换深色后，其上的近黑文字自动反白（换浅色同理）
5. 输出为新文件，原文件不动；逐处变更写入报告

## 局限

- 无 Office 环境下无法像素级渲染验收，预览为示意图；最终观感请以 PowerPoint / WPS 打开为准
- 部分文档预览面板会把"形状+图片填充"渲染为色块，属预览器降级显示，文件本身正确

## 测试

```bash
python tests/make_test_pptx.py /tmp/test.pptx
```

## License

[MIT](LICENSE)
