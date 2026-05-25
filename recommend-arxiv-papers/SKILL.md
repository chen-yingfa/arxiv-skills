---
name: recommend-arxiv-papers
description: Recommends recently fetched arXiv papers based on the user's current research interests. Always read `memory/paper-interests.md` first, then rank papers accordingly. Use when the user asks for paper recommendations, wants to know which new papers are relevant, or asks "what should I read".
---

# Recommend arXiv Papers

Reads recently created paper notes and the user's inferred-interest profile to surface the most relevant papers.

## Research Direction Source

Always read:

- `memory/paper-interests.md`

Use that file as the primary, up-to-date source of user interests and ranking priorities.
If the file conflicts with older assumptions, follow `memory/paper-interests.md`.
If the file is missing, fall back to `projects/` signals and state the fallback clearly.

## Workflow

### Step 1 — Read interest profile

Read `memory/paper-interests.md` and extract:

- High-priority research themes
- Preferred recommendation style and filtering rules
- Any cross-category preferences (e.g., not limited to cs.CL)

### Step 2 — Identify candidate papers

List recently created paper notes in `cyf-vault/learn/papers/`. Focus on notes created or modified in the last few days:

```bash
ls -lt ~/donny/notes/obsidian/cyf-vault/learn/papers/ | head -60
```

### Step 3 — Scan frontmatter and abstracts

For each candidate, read the note's frontmatter (`paper-title`, `tags`, `url`) and the Abstract section. You do not need to download any PDF.

### Step 4 — Score relevance

Rank papers by relevance to `memory/paper-interests.md`. Use these signals:

| Signal | High relevance |
|--------|----------------|
| Topic | Closely matches high-priority themes in `memory/paper-interests.md` |
| Method | Introduces reusable techniques aligned with the user's current research goals |
| Evidence quality | Strong empirical setup, clear ablations, and credible comparisons |
| Personal fit | Explicitly supports the user's stated interests, constraints, or open questions |

Deprioritize according to the current profile in `memory/paper-interests.md`. If no specific deprioritization is listed there, apply this default:
- papers with weak methodological novelty
- papers with weak transfer value to the user's active research direction
- benchmark-only results without clear mechanism or insight
- papers whose main contribution does not match current user goals

### Step 5 — Present recommendations

Output a ranked list in this format:

```
## Recommended Papers — [date]

### Must Read
1. **[Title]** ([Author et al., YYYY]) — [1-sentence relevance reason] — [URL]
...

### Worth Skimming
1. **[Title]** ([Author et al., YYYY]) — [1-sentence relevance reason] — [URL]
...

### Tangentially Related
1. **[Title]** — [1-sentence note on why it's lower priority]
```

Aim for 3–6 "Must Read", 5–10 "Worth Skimming", and briefly note anything tangentially related.

### Step 6 — Update importance field (optional)

If the user confirms they want to mark papers, update the `importance:` field in the note's frontmatter:
- `importance: ⭐️⭐️⭐️⭐️⭐️` — must read
- `importance: ⭐️⭐️⭐️` — worth skimming
- Leave blank for low-priority papers

### Step 7 — Log the session

Write a brief log entry in `meta/agent-action-logs/` noting which papers were recommended and any patterns observed in the batch.

## Tips

- If `fetch-arxiv-cs-cl` has not been run yet, run it first (or ask the user to do so).
- Cross-reference recommendations with existing notes in `cyf-vault/learn/papers/` to flag papers that cite or extend work the user has already read.
- If the user has a more specific question (e.g., "only show me papers about topic X"), filter accordingly before presenting.
- If writing or updating recommendation-note frontmatter tags, do not use `cs.CL` (invalid Obsidian tag); use `cs-cl`.
