---
name: fetch-arxiv-cs-cl
description: Fetches the latest arXiv cs.CL papers and creates Obsidian paper notes with full metadata (title, authors, abstract, URL). Use when the user wants to fetch, import, or download new NLP/CL papers from arXiv, or asks about new papers, recent arxiv papers, or cs.CL papers. Supports optional date range filtering; defaults to the newest batch.
---

# Fetch arXiv cs.CL Papers

Fetches papers from the arXiv cs.CL (Computation and Language) category, creates Obsidian notes in `learn/papers/`, adds cross-reference backlinks to related existing notes, and saves a recommendation summary note. Does NOT download PDFs — only metadata and abstract.

## Prerequisites

```bash
pip install arxiv
```

## Full Workflow

### Step 1 — Ask for date range (if not already specified)

If the user hasn't specified dates, confirm whether they want the **newest batch** (last 2 days, default) or a specific range.

### Step 2 — Fetch papers

```bash
# Newest batch (default)
python ~/.cursor/skills/fetch-arxiv-cs-cl/scripts/fetch_papers.py

# Specific date range
python ~/.cursor/skills/fetch-arxiv-cs-cl/scripts/fetch_papers.py \
  --start-date YYYY-MM-DD --end-date YYYY-MM-DD

# Options
#   --max-results N    Max papers to fetch (default: 100)
#   --request-size N   Papers per API request page (default: 25)
#   --vault PATH       Vault root (default: ~/donny/notes/obsidian/cyf-vault)
```

Rate-limit handling:
- The fetch script paginates into multiple small arXiv API requests by default (`--request-size 25`).
- If you still hit `HTTP 429`/`503`, retry with a smaller page size (for example `--request-size 10`) and, if needed, a narrower date range.

### Step 3 — Add See Also backlinks

After creating notes, run the cross-reference script to populate the "See also" section of each new note with wikilinks to topically similar existing vault papers:

```bash
python ~/.cursor/skills/fetch-arxiv-cs-cl/scripts/cross_reference.py --since-hours 6
```

The script scores pairs by tag overlap (weight 3) and title keyword overlap, adds up to 5 links per note, and skips notes whose "See also" is already populated.

For high-priority papers (must-read / worth-skimming), also manually verify the backlinks make sense — the script uses keyword heuristics, so you should add or remove links where the semantic connection is clear but the keywords diverge (or vice versa).

### Step 4 — Recommend papers

Read the abstracts of the newly created notes and rank them against the user's research direction (see `recommend-arxiv-papers` skill for the full rubric). Produce a ranked list:

```
### Must Read
1. **Title** (Author et al., YYYY) — one-sentence reason — URL

### Worth Skimming
...

### Tangentially Related
...
```

### Step 5 — Save recommendation note

Save the recommendation text as a dated Markdown note in `learn/papers/arxiv-recommendations/`. Create the folder if it doesn't exist.

**Filename:** `YYYY-MM-DD.md` (use the fetch date, not the paper dates)

**Template:**

```markdown
---
date: YYYY-MM-DD
tags:
  - arxiv-recommendation
  - cs-cl
fetch-range: "YYYY-MM-DD to YYYY-MM-DD"
paper-count: N
---
# arXiv cs.CL Recommendations — YYYY-MM-DD

## Must Read
...

## Worth Skimming
...

## Tangentially Related
...

---
*Fetched N papers from cs.CL (YYYY-MM-DD to YYYY-MM-DD).*
```

If a note already exists for that date, append a `## Batch 2` (etc.) section rather than overwriting.

Tag rule: `cs.CL` is not a valid Obsidian tag because of the dot. Always use `cs-cl` for this category tag in frontmatter.

### Step 6 — Log the session

Write an entry in `meta/agent-action-logs/` noting the date range, number of papers fetched, and the recommendation note path.

---

## Note Format (reference)

```yaml
---
paper-title: "..."
authors:
  - "Author Name"
date: YYYY-MM-DD
year: YYYY
month: MM
url: https://arxiv.org/abs/XXXX.XXXXX
venue: ""
tags:
  - paper-note
aliases:
  - "Full Title"
  - "LastName et al., YYYY"
  - "LastName et al. (YYYY)"
code:
importance:
---
TLDR:

Abstract: ...

# See also

- [[Related Paper Title (Author et al., YYYY)]]
```

Notes are saved to `<vault>/learn/papers/`. Existing notes are skipped (not overwritten).

## Notes

- arXiv batches on weekdays. Fetching "last 2 days" reliably captures the most recent announcement across weekends.
- The script respects arXiv's rate limit (3-second delay between requests).
- The cross-reference script uses keyword heuristics — semantic judgment by the agent is still needed for high-priority papers.
