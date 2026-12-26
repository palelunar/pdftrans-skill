[English](README.md) | [简体中文](README.zh-CN.md)

# pdftrans — In-place PDF translation Skill (preserve images & layout)

Translate text in a PDF **in place** into another language — any source/target language pair (e.g. English→Chinese, Chinese→English). Images, vector graphics, tables and layout stay untouched. Distilled from a complete PDF translation workflow: the pitfalls and reusable scripts are captured as a skill to cut repeated trial-and-error and token cost on similar tasks.

## Repository layout

Two subfolders, one per runtime, each a complete installable skill:

```
pdftrans-skill/
├── claude-code/                    # Anthropic Agent Skills format — works with both Claude Code and opencode
│   └── pdftrans/                    # Also used by Codex (Open Agent Skills format)
│       ├── SKILL.md                # name/description frontmatter + workflow, decision tree, error table & pitfalls
│       └── scripts/
│           ├── pdftrans.py         # main script (--dump structure / --plan auto-classify / --show block / rebuild / auto-redraw)
│           ├── translations_template.py  # translation data format doc (JSONL-first, legacy translations.py compatible)
│           └── verify.py           # automated checks (summary output / --pages incremental / report file)
└── deepseek-harness/               # DeepSeek Harness specific
    └── pdftrans/
        ├── SKILL.md
        └── scripts/ (same three scripts)
```

> Note: the `SKILL.md` files are written per platform spec and are **not interchangeable** —
> `claude-code/` follows the Anthropic Agent Skills spec (frontmatter with `name`/`description` only,
> body includes installation locations) and works with Codex, Claude Code, and opencode;
> `deepseek-harness/` targets the DeepSeek Harness skill loader (same two frontmatter fields,
> no Claude-specific install notes in the body). The `scripts/` are identical.

## Format note

Codex, Claude Code and opencode use the same **Open Agent Skills** directory format:

- one directory = one skill, named after the directory
- entry file `SKILL.md`: YAML frontmatter (`name` / `description`) + Markdown body
- optional `scripts/`, `references/` subdirectories, read on demand (keeps context lean)

So `claude-code/pdftrans/` alone can be installed into all three tools.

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

Installs into every detected tool (Codex / Claude Code / opencode / DeepSeek Harness). For Codex, it installs to `~/.agents/skills/pdftrans/`, the standard user-scope skill directory. Restart the session of the tool you installed into, then just say it in natural language ("translate this PDF") — the model picks up `pdftrans` automatically.

To install into one specific tool (or to pass a DeepSeek Harness path), clone the repo and use the local scripts below.

### Local scripts (per-tool selection)

```bash
git clone https://github.com/palelunar/pdftrans-skill.git
cd pdftrans-skill

# macOS / Linux / WSL
./install.sh                        # install into every detected tool
./install.sh codex                  # Codex only
./install.sh claude                 # Claude Code only
./install.sh opencode               # opencode only
./install.sh dsh /path/to/deepseek-harness

# Windows (PowerShell)
.\install.ps1                       # install into every detected tool
.\install.ps1 -Tool codex
.\install.ps1 -Tool claude
.\install.ps1 -Tool opencode
.\install.ps1 -Tool dsh -HarnessPath C:\path\to\deepseek-harness
```

### Manual install

### Codex

```bash
mkdir -p ~/.agents/skills
cp -r claude-code/pdftrans ~/.agents/skills/
```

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

Put the scripts next to the PDF to translate, then four steps (from step 2 on, the agent just fills in translations line by line):

```bash
# 1. Dump the structure: _digest.txt (one line per block — read this for decisions) + _allblocks.json (script self-check)
python pdftrans.py paper.pdf --dump

# 2. Auto-classify: plan.jsonl (one item per line: key + suggested type + source text) + _skipped.txt (auto-skipped blocks with reasons)
python pdftrans.py paper.pdf --plan

# 3. Translate: fill each line's "dst" field; optionally split pages into translations/p001.jsonl etc. and work in batches
#    (inspect any block in full with: python pdftrans.py paper.pdf --show <page> <block-seq>)

# 4. Rebuild + verify (use --pages 3-5 to check only the current batch; details go to _verify_report.txt)
python pdftrans.py paper.pdf paper_translated.pdf
python verify.py paper.pdf paper_translated.pdf
```

- Translation format: JSONL, one JSON object per line (PARA block reflow / SPAN in-place / RECT custom rect); a bad line only affects that line. Legacy `translations.py` (PARA/SPAN/RECT dicts) is still merged automatically when present.
- Dependency: `pip install pymupdf`; Chinese fonts on Windows (simsun.ttc / simhei.ttf), other platforms via `PDFTRANS_SIMSUN` / `PDFTRANS_SIMHEI` env vars.
- Key feature: automatic protection for LaTeX Type1 small-size fonts (CMR6/CMSY6/CMMI6) via full redraw; override with `--redraw-pages`, disable with `--no-redraw`.
- Detailed workflow, classification decision tree, error-fix table, 13 pitfalls, and terminology conventions: see each `SKILL.md`.

## License

[MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)

Section 2 excludes Anthropic and the other parties it defines. Independent users may use their chosen tools under Section 2(c).
