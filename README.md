<p align="center">
  <img src="assets/logo.svg" width="88" alt="Source Anchor logo" />
</p>

# Source Anchor

English | [简体中文](README.zh.md)

**Keep user-submitted inputs as the immutable Ground Truth (`USER-ANCHOR`), quarantine AI guesses and synthetic web/image noise, and prevent long-conversation drift.**

Works natively with **DeepSeek Harness (`dsh`)**, **Google Antigravity**, **Claude Code**, **Codex**, and **Cursor**.

---

## Why Source Anchor?

Most existing anti-hallucination skills only check whether a coding agent invented a file path or faked a test run. In everyday multi-turn work (research, writing, visual reference curation, long coding threads), three different failure modes break reliability:

1. **Long-conversation amnesia & drift**: After context grows or gets compacted, the model forgets or silently waters down the user's original requirements.
2. **Self-reinforcing error accumulation ("Telephone / Model Collapse in one session")**: Turn 1 makes an unverified guess; Turn 3 treats that earlier guess as an established fact and builds Turn 4 on top of it.
3. **Provenance mixing & AI-slop contamination**: User-submitted reference images/specs get blended with unverified internet images, comment-section hearsay, or AI-generated web content.

Source Anchor solves this at the **workflow & runtime layer** by separating every claim across four strict trust tiers and backing multi-turn sessions with an immutable external ledger.

---

## Four-Tier Provenance Model

| Tier | Tag | Mutability | Purpose |
| :--- | :--- | :--- | :--- |
| 1 | `[USER-ANCHOR]` | **Immutable** (explicit user revision only) | User's core topic, exact constraints, uploaded files/images, direct corrections |
| 2 | `[VERIFIED-TOOL]` | Append/update with `--evidence` | Directly read files, command outputs, primary official sources inspected in session |
| 3 | `[WEB-UNVERIFIED]` | Quarantined until primary check | Web snippets, social/comment-section claims, reposted or potentially AI-generated images |
| 4 | `[AI-HYPOTHESIS]` | Ephemeral (must not self-feed) | Model guesses, drafts, interpretations, unverified recall |

**Key Rules Enforced:**
- `[USER-ANCHOR]` cannot be overwritten or paraphrased away by web claims or AI assumptions.
- An unverified `[AI-HYPOTHESIS]` from an earlier turn must never be recycled as a premise in later turns.
- External web references and internet images carry explicit `[WEB-UNVERIFIED]` / synthetic-risk isolation before entering prompts or conclusions.

---

## Installation

### 1. DeepSeek Harness (`dsh`)

**Option A — Native DSH Skill + Global `AGENTS.md` (Recommended, zero dependencies, hot-reloaded)**

Windows (PowerShell):
```powershell
.\scripts\install.ps1 -Target dsh
```

macOS / Linux:
```sh
sh ./scripts/install.sh --target dsh
```

This installs:
- `~/.dsh/skills/source-anchor/` (discovered automatically by `@deepseek-ai/dsh-skill-filesystem`)
- Marked guardrail block inside `~/.dsh/AGENTS.md` (loaded automatically by `@deepseek-ai/dsh-agent-instructions` without overwriting your existing rules)

**Option B — Project-Scoped Installation in Any Repo**
Copy `skills/source-anchor/` into `<project>/.dsh/skills/source-anchor/` (or `<project>/.agents/skills/source-anchor/`) and copy `rules/AGENTS.md` into `<project>/AGENTS.md`.

**Option C — DSH Cordis Plugin Entry (`dsh-source-anchor`)**
This repository also ships `package.json` + `lib/index.js` implementing `ctx.skills.registerProvider(...)` (`inject = ["skills"]`) for Cordis-based DSH plugin loaders.

---

### 2. Google Antigravity

Windows:
```powershell
.\scripts\install.ps1 -Target antigravity
```

macOS / Linux:
```sh
sh ./scripts/install.sh --target antigravity
```

Installs the plugin bundle (`plugin.json`, `rules/AGENTS.md`, `skills/source-anchor/`, `assets/logo.svg`) into `~/.gemini/config/plugins/source-anchor/`.

---

### 3. Claude Code / Shared `~/.agents` / All Targets

```powershell
.\scripts\install.ps1 -Target all
```
or on macOS/Linux:
```sh
sh ./scripts/install.sh --target all
```

To cleanly uninstall:
```powershell
.\scripts\install.ps1 -Target all -Uninstall
```

---

## External Anchor Ledger CLI (`anchor_ledger.py`)

Zero-dependency Python 3 tool (`skills/source-anchor/scripts/anchor_ledger.py`) that persists `[USER-ANCHOR]` outside rolling conversation memory and enforces immutability guards in code:

```bash
# 1. Lock the user's exact core topic
python skills/source-anchor/scripts/anchor_ledger.py init \
  --topic "Build a technical spec strictly from uploaded diagrams; reject unverified forum claims." \
  --ledger .dsh/anchor_ledger.json

# 2. Record immutable user constraints
python skills/source-anchor/scripts/anchor_ledger.py add \
  --ledger .dsh/anchor_ledger.json \
  --tier USER-ANCHOR \
  --content "Keep original part dimensions from uploaded blueprint"

# 3. Quarantine unverified web / comment claims
python skills/source-anchor/scripts/anchor_ledger.py add \
  --ledger .dsh/anchor_ledger.json \
  --tier WEB-UNVERIFIED \
  --source "forum-comment" \
  --synthetic-risk "unverified-hearsay" \
  --content "Comment claims tolerance changed in 2026"

# 4. Run a drift audit (separates USER-ANCHOR from unverified tiers)
python skills/source-anchor/scripts/anchor_ledger.py audit \
  --ledger .dsh/anchor_ledger.json
```

Built-in safety guards:
- Updating or altering a `USER-ANCHOR` entry fails with exit code `2` unless `--user-confirmed-revision` is passed.
- Promoting an entry to `VERIFIED-TOOL` fails with exit code `2` unless `--evidence` is supplied.
- Every write also updates a human-readable Markdown view (`anchor_ledger.md`).

---

## Repository Structure

```text
source-anchor/
├── plugin.json                            # Antigravity plugin manifest
├── package.json                           # DSH Cordis plugin manifest
├── lib/index.js                           # DSH ctx.skills provider entry
├── rules/AGENTS.md                        # Always-on guardrails (DSH/Antigravity/Codex/Cursor)
├── assets/logo.svg                        # Vector logo
├── skills/source-anchor/
│   ├── SKILL.md                           # Open-standard Skill specification
│   ├── agents/openai.yaml                 # Codex / DSH UI metadata
│   ├── resources/response_template.md     # 4-tier separated response template
│   └── scripts/anchor_ledger.py           # Immutable anchor ledger CLI
├── scripts/
│   ├── install.ps1                        # Windows installer / uninstaller
│   └── install.sh                         # POSIX installer / uninstaller
└── tests/
    └── test_source_anchor.py              # Automated test suite
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
