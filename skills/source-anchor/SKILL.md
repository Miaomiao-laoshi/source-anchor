---
name: source-anchor
description: >-
  Anchor user-submitted inputs as the immutable core topic, strictly separate user facts
  from AI hypotheses and unverified or synthetic web content, and prevent long-conversation
  drift or error accumulation. Use when locking ground-truth requirements, auditing AI drafts
  vs. user input, or checking web/image sources for AI contamination.
whenToUse: >-
  Use when the user submits reference materials to lock as ground truth, asks to distinguish
  their statements from AI assumptions, works through a long multi-turn conversation prone to
  amnesia/drift, or evaluates web claims, comment sections, or images for AI-generated pollution.
license: MIT
---

# Source Anchor Protocol

Prevent hallucination, long-conversation amnesia, and "AI-feeding-AI" error accumulation by enforcing strict **provenance isolation** and an external **Anchor Ledger**.

## Core Principle

Every piece of context in a session belongs to one and only one tier:

| Tier | Tag | Mutability | Meaning |
| :--- | :--- | :--- | :--- |
| 1 | `[USER-ANCHOR]` | Immutable (user-only) | User's core topic, constraints, uploaded files/images, explicit corrections |
| 2 | `[VERIFIED-TOOL]` | Append/update on re-run | Directly inspected files, tool outputs, primary official docs |
| 3 | `[WEB-UNVERIFIED]` | Never treated as fact alone | Web snippets, comment sections, secondary blogs, unverified web images |
| 4 | `[AI-HYPOTHESIS]` | Ephemeral; must not self-feed | Model guesses, drafts, interpretations, recalled memory not re-verified |

**Golden Rule**: An `[AI-HYPOTHESIS]` or `[WEB-UNVERIFIED]` item must **never** silently become a premise for the next turn or overwrite a `[USER-ANCHOR]`.

## Workflow

### Step 1: Lock the User's Core Topic & Anchor Ledger

When the user submits foundational material, constraints, or starts a multi-turn task:

1. Extract the **Core Topic** and every explicit user constraint/fact into `[USER-ANCHOR]` items—preserving the user's exact wording, numbers, filenames, and boundaries instead of paraphrasing them loosely.
2. For multi-turn tasks or workspaces where drift is likely, persist the ledger on disk using `scripts/anchor_ledger.py` (resolved relative to this skill's base directory; store the ledger in `.agents/anchor_ledger.json`, `.dsh/anchor_ledger.json`, or a session scratch file):
   - Initialize: `python scripts/anchor_ledger.py init --topic "<exact user core topic>" --ledger "<path>"`
   - Record user anchors: `python scripts/anchor_ledger.py add --ledger "<path>" --tier USER-ANCHOR --content "<exact requirement/fact>" --source "user-turn-1"`
3. If the task is a single-turn response without file persistence, maintain the same four-tier separation visibly in the response structure (see [resources/response_template.md](resources/response_template.md)).

### Step 2: Enforce Strict Content Separation in Responses

Whenever summarizing, analyzing, planning, or building from mixed inputs:

1. **Quote or group `[USER-ANCHOR]` separately** from `[AI-HYPOTHESIS]` and `[WEB-UNVERIFIED]`.
   - Never write "you mentioned X" unless X is verbatim or directly verified in `[USER-ANCHOR]`.
   - When expanding on the user's input (e.g., filling gaps, proposing architecture, writing image prompts), explicitly mark added details as `[AI-HYPOTHESIS]` so the user can tell what came from them vs. what the AI added.
2. **Audit every reused assumption**: Before building Step N+1 on top of Step N, check whether Step N's conclusion was `[VERIFIED-TOOL]`/`[USER-ANCHOR]` or merely an unverified `[AI-HYPOTHESIS]`. If it was a hypothesis, re-verify it or flag it as unconfirmed rather than compounding it.

### Step 3: Anti-Synthetic & Web Provenance Gate (防“AI 喂 AI”二次污染)

When evaluating external web text, comment sections, or reference images (especially for research or image-generation workflows):

1. **Source Hygiene Check**:
   - Classify secondary articles, social media/comment-section claims, and uncredited web images as `[WEB-UNVERIFIED]`.
   - Check for synthetic/pollution risk signals: missing primary citation, circular references across SEO/AI-farm pages, visual artifacts or unverified reposts, or claims contradicting primary documentation / `[USER-ANCHOR]`.
2. **No Silent Blending into Prompts or Facts**:
   - If generating images or image prompts from user references + external inspiration, keep user-supplied subject/style requirements under `[USER-ANCHOR]` and isolate external/model additions under `[WEB-UNVERIFIED]` or `[AI-HYPOTHESIS]`.
   - Never treat comment-section hearsay or unverified web visuals as authoritative reality; either trace back to a primary source (`[VERIFIED-TOOL]`) or keep them quarantined and explicitly flagged.

### Step 4: Long-Conversation Drift Check & Recovery

Run a drift check before final delivery, after tool-heavy investigations, or whenever the user suspects forgetting/drift:

1. If using a ledger file, run:
   - `python scripts/anchor_ledger.py audit --ledger "<path>"`
   - `python scripts/anchor_ledger.py show --ledger "<path>" --tier USER-ANCHOR`
2. Check every proposed conclusion or output against all `[USER-ANCHOR]` entries:
   - Did any `[USER-ANCHOR]` constraint get dropped, weakened, or contradicted?
   - Did any `[AI-HYPOTHESIS]` sneak in as an assumed fact?
   - Did any `[WEB-UNVERIFIED]` item override user input?
3. If a conflict or forgotten requirement is detected:
   - Stop and surface the mismatch explicitly.
   - Re-read the original source file / ledger or ask the user to confirm before proceeding.

## Verification

Confirm the ledger and provenance separation are working by running:
- `python scripts/anchor_ledger.py audit --ledger "<path>"` — verify `[USER-ANCHOR]` items remain intact, immutable, and separated from `[AI-HYPOTHESIS]` and `[WEB-UNVERIFIED]`.
