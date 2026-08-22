[English](README.md) | [简体中文](README.zh-CN.md)

# pdftrans — In-place PDF translation Skill (preserve images & layout)

Translate text in a PDF **in place** into another language — any source/target language pair (e.g. English→Chinese, Chinese→English). Images, vector graphics, tables and layout stay untouched. Distilled from a complete PDF translation workflow: the pitfalls and reusable scripts are captured as a skill to cut repeated trial-and-error and token cost on similar tasks.

## Repository layout

Two subfolders, one per runtime, each a complete installable skill:

```
pdftrans-skill/
├── claude-code/                    # Anthropic Agent Skills format — works with both Claude Code and opencode
│   └── pdftrans/
│       ├── SKILL.md                # name/description frontmatter + workflow & pitfalls
│       └── scripts/
│           ├── pdftrans.py         # main rebuild script (dump / auto-redraw / verify / draw)
│           ├── translations_template.py  # translation data template (PARA / SPAN / RECT)
│           └── verify.py           # automated checks (images / numbers / overlaps / ink / leftovers)
└── deepseek-harness/               # DeepSeek Harness specific
    └── pdftrans/
        ├── SKILL.md
        └── scripts/ (same three scripts)
```

> Note: the `SKILL.md` files differ slightly — `claude-code/` follows the Anthropic Agent Skills spec (shared by Claude Code and opencode); `deepseek-harness/` targets the DeepSeek Harness skill loader. The `scripts/` are identical.

## Format note

Claude Code and opencode use the **same skill format** (Anthropic Agent Skills):

- one directory = one skill, named after the directory
- entry file `SKILL.md`: YAML frontmatter (`name` / `description`) + Markdown body
- optional `scripts/`, `references/` subdirectories, read on demand (keeps context lean)

So `claude-code/pdftrans/` alone can be installed into both tools.

## Installation

### One-liner (recommended)

Copy and run in your terminal — **no clone needed**. The script downloads the repo on the fly, detects each tool's skill directory and copies the right subfolder for you:

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.ps1 | iex
```

**macOS / Linux / WSL**

```bash
curl -fsSL https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.sh | bash
```

Installs into every detected tool (Claude Code / opencode / DeepSeek Harness). Restart the session of the tool you installed into, then just say it in natural language ("translate this PDF") — the model picks up `pdftrans` automatically.

To install into one specific tool (or to pass a DeepSeek Harness path), clone the repo and use the local scripts below.

### Local scripts (per-tool selection)

```bash
git clone https://github.com/palelunar/pdftrans-skill.git
cd pdftrans-skill

# macOS / Linux / WSL
./install.sh                        # install into every detected tool
./install.sh claude                 # Claude Code only
./install.sh opencode               # opencode only
./install.sh dsh /path/to/deepseek-harness

# Windows (PowerShell)
.\install.ps1                       # install into every detected tool
.\install.ps1 -Tool claude
.\install.ps1 -Tool opencode
.\install.ps1 -Tool dsh -HarnessPath C:\path\to\deepseek-harness
```

### Manual install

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

(Or place it under a project-level `.opencode/skill/pdftrans/` to scope it to that project.)

### DeepSeek Harness (DSH)

```bash
cp -r deepseek-harness/pdftrans <harness-checkout>/.agents/skills/
# Takes effect in a new session (or after restarting the harness)
```

## Usage

Put the scripts next to the PDF to translate, then three steps:

```bash
# 1. Dump the structure reference (then write translations.py; the script validates keys against it)
python pdftrans.py paper.pdf --dump

# 2. Write translations: copy translations_template.py to translations.py, fill in PARA / SPAN / RECT

# 3. Rebuild + verify
python pdftrans.py paper.pdf paper_translated.pdf
python verify.py paper.pdf paper_translated.pdf
```

- Dependency: `pip install pymupdf`; Chinese fonts on Windows (simsun.ttc / simhei.ttf), other platforms via `PDFTRANS_SIMSUN` / `PDFTRANS_SIMHEI` env vars.
- Key feature: automatic protection for LaTeX Type1 small-size fonts (CMR6/CMSY6/CMMI6) via full redraw; override with `--redraw-pages`, disable with `--no-redraw`.
- Detailed workflow, 12 pitfalls, and terminology conventions: see each `SKILL.md`.

## License

MIT
