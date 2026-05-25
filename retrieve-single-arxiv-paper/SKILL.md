---
name: retrieve-single-arxiv-paper
description: Retrieves metadata for one arXiv paper, creates or updates its Obsidian paper note, and fills TLDR and See also backlinks. Use when the user asks about one specific paper, asks to import a known paper title, or wants a single paper note completed.
---

# Retrieve Single arXiv Paper

Retrieve one paper at a time using a plugin-first workflow.

## Goal

For a given title:

1. Use Paper Note Filling plugin when available.
2. Keep plugin-created note template with an empty `TLDR:` (manual-authoring default).
3. Fill `TLDR:` and `# See also` in the resulting note during skill execution.
4. If plugin is unavailable, use fallback script to retrieve from arXiv and create/update the note.

## Workflow

### Step 1 - Verify source

- Confirm the paper is on arXiv (or has an arXiv preprint).
- If not found on arXiv, report clearly and do not invent metadata.

### Step 2 - Plugin-first attempt

Use Obsidian Paper Note Filling plugin to create/import the paper note in `learn/papers/`.

- Preferred command behavior: import by arXiv URL or title.
- Expected output: note with frontmatter and abstract.

If plugin is not available in the environment, switch to fallback.

### Step 3 - Fallback retrieval

Run:

```bash
python .cursor/skills/retrieve-single-arxiv-paper/scripts/fetch_single_paper.py \
  --title "Paper Title" \
  --vault "/absolute/path/to/vault"
```

Optional:

```bash
--year YYYY --first-author-last "LastName"
```

This fallback script:

- Queries arXiv by title.
- Creates a paper note if missing.
- Locates plugin-created notes by URL/title to avoid duplicates.
- Fills `TLDR:` if empty.
- Fills `# See also` with vault backlinks if empty.

### Step 4 - Verify note quality

Check the note has:

- Correct title, authors, date, url.
- Non-empty `TLDR:`.
- `# See also` links (or explicit note that no close links were found).

### Step 5 - Report concise outcome

Return:

- arXiv URL used
- note path created/updated
- whether plugin path or fallback path was used

## Batch Usage (multiple papers)

Use the same single-paper script repeatedly:

```bash
python .cursor/skills/retrieve-single-arxiv-paper/scripts/fetch_single_paper.py --title "..."
```

Do not skip papers silently; report misses explicitly.
