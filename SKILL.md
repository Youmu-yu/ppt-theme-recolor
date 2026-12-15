---
name: ppt-theme-recolor
description: PPT 一键换色。检测演示文稿的主题色（支持多主题分组），按使用者指定的配色方案或首页自动取色，统一或分套更换主题色，并按规则联动修改形状、线条、渐变、图案、阴影、文字与对比度。当使用者要求"换 PPT 主题色 / 换配色 / 统一颜色 / 改模板颜色"时使用。
---

# PPT 一键换色

所有行为规则以 `reference/需求与规则.md` 为唯一依据，冲突时先与使用者确认。

脚本入口：`scripts/recolor_cli.py`（需 Python 3.10+：`python scripts/recolor_cli.py ...`）。
所有命令在**复制到工作区的 PPTX 副本**上操作；原文件永远不动。

环境准备：首次运行时如缺少依赖，执行 `pip install python-pptx lxml pillow`；本机无 Python 时先告知使用者安装后再继续。

## 工作流（每步必须按顺序，决策点必须停下来等使用者回答）

### 第 1 步 · 检测多主题

```bash
python scripts/recolor_cli.py inspect "文件.pptx" --json inspect.json
```

把输出清单翻译成人话告诉使用者：检测到几套主题色、每套的着色 1–6 旧色值、各套用在哪些页面。

### 第 2 步 · 决策（用提问工具逐项问，一次问完）

1. **全部统一为一套**，还是保留多套 / 只改部分？后者继续问：哪些页面用哪套主题色。
2. 每套主题色由**几个颜色**构成：1 个还是 2–6 个？
   - 1 个 → 继续问：**纯色填充**（着色 1–6 全同色）还是**单色深浅序列**（同一色相 6 个深浅档，用 `mapping.shades_of` 生成）？
3. 有配色方案 → 直接收集色值；没有 → 走第 3 步自动取色。

### 第 3 步 · 取色与确认（无方案时）

```bash
python scripts/recolor_cli.py extract "文件.pptx" --count N --swatch 色卡.png
```

- N = 上一步确定的个数；多套主题自动取色按规则错开名次（第 1 套 1~N 名，第 2 套 1 名 + N+1 起顺延……），每套各生成一张色卡。
- **推荐色经过可读性校正**（`readability_adjust`）：占比色亮度在 0.30–0.70 之外时，推荐同色相的可读变体并标注"占比原色"，同时说明理由（如"占比第一是浅蓝，作为着色偏浅，推荐更深一点的同色系"）。
- **必须把色卡图展示给使用者确认**。取到黑/中性灰时明确提示由使用者判断，可指定替代色；使用者可坚持换回占比原色。
- stderr 会说明取色途径（渲染 / 降级），降级途径时告知使用者"占比为近似值"。

### 第 4 步 · 应用

把决策结果写成配置 JSON：

```json
{
  "output": "可省略；省略时默认 原文件同目录/原名_换色.pptx",
  "themes": {
    "ppt/theme/theme1.xml": {"accents": ["#C00000","#E36C09","#C00000","#E36C09","#C00000","#E36C09"], "overrides": {}}
  },
  "slide_theme": {"1": "ppt/theme/theme1.xml", "2": "ppt/theme/theme1.xml"}
}
```

- `accents` 必须是 6 个（循环展开用 `mapping.expand_palette`；单色深浅序列用 `mapping.shades_of`）。
- `overrides` 仅当使用者指定改文字/背景色时填 `dk1/lt1/dk2/lt2`；超链接永不填。
- `slide_theme` 只列要改的页；保留多套时不同页面指向不同 theme 部件；统一方案则全部页面指向同一部件。

```bash
python scripts/recolor_cli.py apply "文件.pptx" --config config.json --report 变更报告.md
```

### 第 5 步 · 验证与交付

1. 命令返回码非 0 = 校验失败，禁止交付，排查后重试。
2. 生成改色前后对比示意图（无渲染器环境下的替代预览）：

```bash
python scripts/recolor_cli.py preview "原文件.pptx" --pages 1 2 --out before
python scripts/recolor_cli.py preview "原名_换色.pptx" --pages 1 2 --out after
```

3. 交付三样：换色后的新文件、`变更报告.md`、对比示意图。**自己先看一遍对比图**，发现大面积异常（如该改的没改、不该改的改了）先排查再交付。
4. 提醒使用者：图表 / SmartArt 为自动改色 + 报告中列出了需人工抽查的项。
5. **预览面板局限**：部分文档预览面板对"自选形状+图片/纹理填充"（sp+blipFill）可能渲染为着色色块，这是预览器的降级显示，文件本身正确——以 PowerPoint / WPS 实际打开效果为准。

## 硬规则（不许违反）

- 原文件永远不动；新文件、变更报告、对比示意图默认全部放在**原文件同一目录**（原名_换色.pptx / 原名_变更报告.md），除非使用者另行指定。
- 取色结果必须经使用者确认后才 apply。
- 结果只另存为新文件，原文件不动。
- 校验不通过不得交付。
- 未匹配上任何规则的颜色写入报告兜底清单，不许静默处理。
