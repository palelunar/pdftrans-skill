[English](README.md) | 简体中文

# pdftrans — PDF 原位翻译 Skill（保留图片与版式）

把 PDF 中的文本**在原位置替换**为另一种语言（不限源语言/目标语言，如英译中、中译英），图片、矢量图、表格、版式一律不动。
沉淀自一次完整的论文翻译实践，把踩过的坑与可复用脚本固化成 skill，减少同类任务的重复试错与 token 消耗。

## 仓库结构

本仓库按运行环境分两个子文件夹，各自是一个完整可安装的 skill：

```
pdftrans-skill/
├── claude-code/                    # Anthropic Agent Skills 格式 —— Claude Code 与 opencode 通用
│   └── pdftrans/
│       ├── SKILL.md                # name/description frontmatter + 流程/踩坑清单
│       └── scripts/
│           ├── pdftrans.py         # 重建主脚本（结构导出/自动重绘/校验/绘制）
│           ├── translations_template.py  # 译文数据结构模板（PARA/SPAN/RECT）
│           └── verify.py           # 自动验证（图片/数字/重叠/墨迹/残留英文）
└── deepseek-harness/               # DeepSeek Harness 专用
    └── pdftrans/
        ├── SKILL.md
        └── scripts/（同上三个脚本）
```

> 说明：`claude-code/` 与 `deepseek-harness/` 中的 `SKILL.md` 略有差异——
> 前者按 Anthropic Agent Skills 规范编写，Claude Code 与 opencode 通用；
> 后者面向 DeepSeek Harness 的 skill 加载机制。`scripts/` 完全相同。

## 格式说明

Claude Code 与 opencode 的 skill 采用**同一种格式**（Anthropic Agent Skills）：

- 一个目录 = 一个 skill，目录名即 skill 名
- 入口文件 `SKILL.md`：YAML frontmatter（`name` / `description`）+ Markdown 正文
- 可带 `scripts/`、`references/` 等子目录，按需读取，不占用上下文

因此 `claude-code/pdftrans/` 一份即可同时安装到两个工具。

## 安装

### 一行命令安装（推荐）

**无需 clone**，直接把下面的命令复制到终端执行即可。脚本会现场下载仓库、自动检测各工具的 skill 目录并复制正确的子文件夹：

**Windows（PowerShell）**

```powershell
irm https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.ps1 | iex
```

**macOS / Linux / WSL**

```bash
curl -fsSL https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.sh | bash
```

默认安装到所有检测到的工具（Claude Code / opencode / DeepSeek Harness）。重启对应工具的会话后，直接用自然语言说"翻译这个 PDF"即可——模型会自动匹配并调用 `pdftrans`。

如需安装到**指定工具**（或指定 DeepSeek Harness 路径），clone 仓库后使用下面的本地脚本：

### 本地脚本（可指定工具）

```bash
git clone https://github.com/palelunar/pdftrans-skill.git
cd pdftrans-skill

# macOS / Linux / WSL
./install.sh                        # 安装到所有检测到的工具
./install.sh claude                 # 仅 Claude Code
./install.sh opencode               # 仅 opencode
./install.sh dsh /path/to/deepseek-harness

# Windows（PowerShell）
.\install.ps1                       # 安装到所有检测到的工具
.\install.ps1 -Tool claude
.\install.ps1 -Tool opencode
.\install.ps1 -Tool dsh -HarnessPath C:\path\to\deepseek-harness
```

### 手动安装

### Claude Code

```bash
mkdir -p ~/.claude/skills
cp -r claude-code/pdftrans ~/.claude/skills/
```

### opencode

```bash
mkdir -p ~/.config/opencode/skill
cp -r claude-code/pdftrans ~/.config/opencode/skill/
```

（或放入项目级 `.opencode/skill/pdftrans/`，仅该项目生效。）

### DeepSeek Harness（DSH）

```bash
cp -r deepseek-harness/pdftrans <harness-checkout>/.agents/skills/
# 新会话（或重启 harness）后 skill catalog 才会索引到它
```

## 使用

把 skill 里的脚本放到**待翻译 PDF 同目录**，三步完成：

```bash
# 1. 导出结构参考（据此编写 translations.py，脚本会校验键与原文）
python pdftrans.py paper.pdf --dump

# 2. 编写译文：复制 translations_template.py 为 translations.py，填 PARA/SPAN/RECT 三个字典

# 3. 重建 + 验证
python pdftrans.py paper.pdf paper_translated.pdf
python verify.py paper.pdf paper_translated.pdf
```

- 依赖：`pip install pymupdf`；Windows 中文字体（宋体 simsun.ttc / 黑体 simhei.ttf），其它平台可用 `PDFTRANS_SIMSUN` / `PDFTRANS_SIMHEI` 环境变量指定。
- 关键能力：LaTeX Type1 小字号字体（CMR6/CMSY6/CMMI6）自动保护（全量重绘），`--redraw-pages` 可手动指定，`--no-redraw` 可关闭。
- 详细流程、12 条踩坑清单、术语约定见各 `SKILL.md`。

## License

MIT
