#!/usr/bin/env python3
"""Retrieve one arXiv paper by title and create/update an Obsidian note.

Features:
- Query arXiv by title (with fuzzy best-match selection).
- Create note in learn/papers/ if missing.
- Fill TLDR and See also sections when empty.
- Preserve existing handwritten TLDR/See also content.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

import arxiv


STOPWORDS = {
    "a",
    "an",
    "the",
    "of",
    "in",
    "for",
    "on",
    "with",
    "by",
    "and",
    "or",
    "to",
    "is",
    "are",
    "via",
    "from",
    "at",
    "as",
    "its",
    "that",
    "this",
    "we",
    "our",
    "large",
    "language",
    "model",
    "models",
    "llm",
    "llms",
    "towards",
    "using",
}


@dataclass
class MatchResult:
    paper: arxiv.Result
    score: float


def sanitize_filename(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\n\r]', "", name).strip()


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def similarity(a: str, b: str) -> float:
    aa = re.sub(r"[^a-z0-9 ]", "", a.lower())
    bb = re.sub(r"[^a-z0-9 ]", "", b.lower())
    return SequenceMatcher(None, aa, bb).ratio()


def title_keywords(text: str) -> set[str]:
    words = re.findall(r"\b[a-z]{3,}\b", text.lower())
    return {w for w in words if w not in STOPWORDS}


def summarize_tldr(title: str, abstract: str) -> str:
    abstract = clean_text(abstract)
    if not abstract:
        return (
            "TLDR: This paper introduces a method, evaluates it empirically, "
            "and reports its main practical implications."
        )

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract) if s.strip()]
    if not sentences:
        return (
            "TLDR: This paper introduces a method, evaluates it empirically, "
            "and reports its main practical implications."
        )

    def pick_sentence(patterns: list[str]) -> str | None:
        for s in sentences:
            low = s.lower()
            if any(p in low for p in patterns):
                return s
        return None

    problem = sentences[0]
    method = pick_sentence(["we propose", "we present", "we introduce", "in this work", "we develop"])
    result = pick_sentence(["results show", "we show", "outperform", "improve", "achieve", "reduce"])

    chosen: list[str] = []
    for s in [problem, method, result]:
        if s and s not in chosen:
            chosen.append(s)
        if len(chosen) == 2:
            break

    tldr = " ".join(chosen)
    words = tldr.split()
    if len(words) > 55:
        tldr = " ".join(words[:55]).rstrip(" ,.;:") + "..."
    return f"TLDR: {tldr}"


def parse_frontmatter(content: str) -> tuple[dict[str, str], str, str]:
    if not content.startswith("---"):
        return {}, "", content
    end = content.find("\n---", 3)
    if end == -1:
        return {}, "", content
    fm = content[4:end].strip("\n")
    rest = content[end + 4 :].lstrip("\n")
    fields: dict[str, str] = {}
    for line in fm.splitlines():
        if ":" in line and not line.strip().startswith("-"):
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip().strip('"')
    return fields, fm, rest


def normalize_arxiv_url(url: str) -> str:
    normalized = url.strip()
    normalized = normalized.replace("http://", "https://")
    normalized = normalized.replace("/pdf/", "/abs/")
    if normalized.endswith(".pdf"):
        normalized = normalized[:-4]
    normalized = re.sub(r"v\d+$", "", normalized)
    return normalized


def extract_title_and_url(content: str, fallback_stem: str) -> tuple[str, str]:
    fields, _, _ = parse_frontmatter(content)
    title = fields.get("paper-title", "").strip()
    url = fields.get("url", "").strip()

    if not title:
        mt = re.search(r"^#\s*Title\s*\n(.+)$", content, flags=re.MULTILINE)
        if mt:
            title = mt.group(1).strip()
    if not url:
        mu = re.search(r"^#\s*URL\s*\n(.+)$", content, flags=re.MULTILINE)
        if mu:
            url = mu.group(1).strip().split()[0]

    if not title:
        title = fallback_stem
    return title, normalize_arxiv_url(url) if url else ""


def find_existing_note_path(papers_dir: Path, canonical_stem: str, title: str, url: str) -> Path | None:
    canonical_path = papers_dir / f"{canonical_stem}.md"
    if canonical_path.exists():
        return canonical_path

    title_norm = clean_text(title).lower()
    url_norm = normalize_arxiv_url(url)
    for file in papers_dir.glob("*.md"):
        try:
            content = file.read_text(encoding="utf-8")
        except Exception:
            continue
        note_title, note_url = extract_title_and_url(content, file.stem)
        if note_url and url_norm and note_url == url_norm:
            return file
        if clean_text(note_title).lower() == title_norm:
            return file
    return None


def build_see_also_links(papers_dir: Path, current_stem: str, title: str, abstract: str, limit: int = 5) -> list[str]:
    query_kw = title_keywords(f"{title} {abstract}")
    if not query_kw:
        return []

    scored: list[tuple[int, str]] = []
    for file in papers_dir.glob("*.md"):
        if file.stem == current_stem:
            continue
        try:
            content = file.read_text(encoding="utf-8")
        except Exception:
            continue
        fields, _, _ = parse_frontmatter(content)
        cand_title = fields.get("paper-title", file.stem)
        cand_kw = title_keywords(cand_title)
        overlap = len(query_kw & cand_kw)
        if overlap >= 2:
            scored.append((overlap, file.stem))

    scored.sort(key=lambda x: (-x[0], x[1]))
    return [f"[[{name}]]" for _, name in scored[:limit]]


def make_note_content(paper: arxiv.Result, see_also_links: list[str]) -> tuple[str, str]:
    title = clean_text(paper.title)
    abstract = clean_text(paper.summary)
    first_author_last = paper.authors[0].name.split()[-1] if paper.authors else "Unknown"
    year = paper.published.year
    date_str = paper.published.strftime("%Y-%m-%d")
    month = paper.published.month
    arxiv_id = paper.entry_id.split("/")[-1]
    url = f"https://arxiv.org/abs/{arxiv_id}"
    alias_short = f"{first_author_last} et al., {year}"
    alias_paren = f"{first_author_last} et al. ({year})"
    authors_yaml = "\n".join(f'  - "{a.name}"' for a in paper.authors)
    filename = sanitize_filename(f"{title} ({first_author_last} et al., {year}).md")
    tldr = summarize_tldr(title, abstract)
    see_also_block = "\n".join(f"- {link}" for link in see_also_links)
    if see_also_block:
        see_also_block += "\n"

    content = f"""---
paper-title: "{title.replace('"', '\\"')}"
authors:
{authors_yaml}
date: {date_str}
year: {year}
month: {month:02d}
url: {url}
venue: ""
tags:
  - paper-note
aliases:
  - "{title.replace('"', '\\"')}"
  - "{alias_short}"
  - "{alias_paren}"
code:
importance:
---
{tldr}

Abstract:

{abstract}

# Method



# Result



---

# Thoughts



---

# See also

{see_also_block}"""
    return filename, content


def update_tldr_if_empty(content: str, tldr_line: str) -> tuple[str, bool]:
    match = re.search(r"^TLDR:\s*(.*)$", content, flags=re.MULTILINE)
    if match:
        existing = match.group(1).strip()
        if existing:
            return content, False
        updated = re.sub(r"^TLDR:\s*$", tldr_line, content, count=1, flags=re.MULTILINE)
        if updated == content:
            updated = re.sub(r"^TLDR:\s*.*$", tldr_line, content, count=1, flags=re.MULTILINE)
        return updated, updated != content

    # Legacy plugin format support: "# TLDR" section with empty body.
    section = re.search(r"(#\s*TLDR\s*\n)([\s\S]*?)(\n#\s)", content, flags=re.IGNORECASE)
    if section:
        body = section.group(2).strip()
        if body:
            return content, False
        tldr_body = tldr_line.replace("TLDR: ", "", 1).strip()
        replacement = section.group(1) + tldr_body + "\n\n" + section.group(3)
        updated = content[: section.start()] + replacement + content[section.end() :]
        return updated, updated != content

    return content, False


def update_see_also_if_empty(content: str, links: list[str]) -> tuple[str, bool]:
    if not links:
        return content, False
    pattern = r"(#\s*See also\s*\n)([\s\S]*)$"
    match = re.search(pattern, content, flags=re.IGNORECASE)
    if not match:
        return content, False
    tail = match.group(2).strip()
    if tail:
        return content, False
    link_block = "\n".join(f"- {l}" for l in links) + "\n"
    updated = re.sub(pattern, rf"\1\n{link_block}", content, count=1, flags=re.IGNORECASE)
    return updated, updated != content


def find_best_match(title: str, year: int | None, first_author_last: str | None) -> MatchResult | None:
    client = arxiv.Client(num_retries=3, delay_seconds=2)
    searches = [
        arxiv.Search(query=f'ti:"{title}"', max_results=8),
        arxiv.Search(query=title, max_results=8),
    ]
    candidates: list[MatchResult] = []
    for search in searches:
        for paper in client.results(search):
            score = similarity(title, clean_text(paper.title))
            if year and paper.published.year == year:
                score += 0.08
            if first_author_last and paper.authors:
                if first_author_last.lower() == paper.authors[0].name.split()[-1].lower():
                    score += 0.08
            candidates.append(MatchResult(paper=paper, score=score))
        if candidates:
            break
    if not candidates:
        return None
    candidates.sort(key=lambda x: x.score, reverse=True)
    top = candidates[0]
    if top.score < 0.55:
        return None
    return top


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieve one arXiv paper and create/update note.")
    parser.add_argument("--title", required=True, help="Paper title")
    parser.add_argument("--vault", default=str(Path.home() / "donny/notes/obsidian/cyf-vault"))
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--first-author-last", default=None)
    args = parser.parse_args()

    vault = Path(args.vault).expanduser().resolve()
    papers_dir = vault / "learn" / "papers"
    papers_dir.mkdir(parents=True, exist_ok=True)

    best = find_best_match(args.title, args.year, args.first_author_last)
    if not best:
        print(f"MISS\t{args.title}\tNo confident arXiv match")
        return

    paper = best.paper
    title = clean_text(paper.title)
    abstract = clean_text(paper.summary)
    first_author_last = paper.authors[0].name.split()[-1] if paper.authors else "Unknown"
    year = paper.published.year
    stem = sanitize_filename(f"{title} ({first_author_last} et al., {year})")
    url = f"https://arxiv.org/abs/{paper.entry_id.split('/')[-1]}"
    path = find_existing_note_path(papers_dir, stem, title, url)
    if path is None:
        path = papers_dir / f"{stem}.md"
    links = build_see_also_links(papers_dir, stem, title, abstract)

    if not path.exists():
        filename, content = make_note_content(paper, links)
        path = papers_dir / filename
        path.write_text(content, encoding="utf-8")
        print(f"CREATED\t{args.title}\t{path.relative_to(vault)}\t{paper.entry_id}")
        return

    content = path.read_text(encoding="utf-8")
    tldr_line = summarize_tldr(title, abstract)
    content, tldr_changed = update_tldr_if_empty(content, tldr_line)
    content, see_changed = update_see_also_if_empty(content, links)

    if tldr_changed or see_changed:
        path.write_text(content, encoding="utf-8")
        changes = []
        if tldr_changed:
            changes.append("TLDR")
        if see_changed:
            changes.append("SEE_ALSO")
        change_str = ",".join(changes)
        print(f"UPDATED\t{args.title}\t{path.relative_to(vault)}\t{change_str}\t{paper.entry_id}")
    else:
        print(f"SKIPPED\t{args.title}\t{path.relative_to(vault)}\tAlready populated")


if __name__ == "__main__":
    main()
