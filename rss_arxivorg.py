#!/usr/bin/env python3
"""
Fetch arXiv articles via API, translate, and save by topic.

Config file (YAML) example:
  data_dir: data
  translate: true
  translate_language: Russian
  openai_model: "gpt-4.1-mini"
  max_days: 5
  max_count: 0
  search_terms:
    - GenAI
    - LLM
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import arxiv
import yaml
from openai import OpenAI
from pydantic import BaseModel


class TranslationResponse(BaseModel):
    """Structured response from OpenAI for translation with topic detection."""
    translated_title: str
    translated_body: str
    topic: str  # single word topic, e.g. "GenAI", "physics", "chemistry"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    translate: bool
    translate_language: str
    simplify: bool
    openai_model: str
    max_days: int
    max_count: int  # 0 = unlimited
    search_terms: tuple[str, ...]


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _settings_from_sources(config_path: Path) -> Settings:
    cfg = _load_yaml(config_path)

    raw_data_dir = cfg.get("data_dir", "data")
    if not raw_data_dir or not isinstance(raw_data_dir, str):
        raw_data_dir = "data"
    data_dir = Path(raw_data_dir)

    translate = cfg.get("translate", False)
    if not isinstance(translate, bool):
        translate = False

    translate_language = cfg.get("translate_language", "Russian")
    if not translate_language or not isinstance(translate_language, str):
        translate_language = "Russian"

    simplify = cfg.get("simplify", False)
    if not isinstance(simplify, bool):
        simplify = False

    openai_model = cfg.get("openai_model", "gpt-4.1-mini")
    if not openai_model or not isinstance(openai_model, str):
        openai_model = "gpt-4.1-mini"

    max_days = cfg.get("max_days", 5)
    if not isinstance(max_days, int) or max_days < 1:
        max_days = 5

    max_count = cfg.get("max_count", 0)
    if not isinstance(max_count, int) or max_count < 0:
        max_count = 0

    search_terms_raw = cfg.get("search_terms", [])
    if isinstance(search_terms_raw, list):
        search_terms = tuple(str(t) for t in search_terms_raw if t)
    else:
        search_terms = ()

    return Settings(
        data_dir=data_dir,
        translate=translate,
        translate_language=translate_language,
        simplify=simplify,
        openai_model=openai_model,
        max_days=max_days,
        max_count=max_count,
        search_terms=search_terms,
    )


def _safe_stem(value: str) -> str:
    s = value.strip()
    s = re.sub(r"\s+", " ", s)
    # Keep filename friendly for Windows: letters/digits/._- and spaces
    s = re.sub(r"[^0-9A-Za-zА-Яа-яЁё ._-]+", "_", s)
    s = s.strip(" ._-")
    return s[:120] if len(s) > 120 else s


def _entry_id_for_filename(entry: Any, index: int) -> str:
    link = (entry.get("link") or "").strip()
    m = re.search(r"arxiv\.org/abs/([^?#/]+)", link, flags=re.IGNORECASE)
    if m:
        return m.group(1)
    title = (entry.get("title") or "").strip()
    stem = _safe_stem(title) or f"item_{index:04d}"
    return stem


def _entry_content_text(entry: Any) -> str:
    title = (entry.get("title") or "").strip()
    link = (entry.get("link") or "").strip()
    published = (entry.get("published") or entry.get("updated") or "").strip()
    summary = (entry.get("summary") or "").strip()

    # Some feeds provide richer content list.
    content_parts: list[str] = []
    content = entry.get("content")
    if isinstance(content, list):
        for c in content:
            if isinstance(c, dict):
                v = (c.get("value") or "").strip()
                if v:
                    content_parts.append(v)
    content_text = "\n\n".join(content_parts).strip()

    parts = [
        f"Title: {title}".rstrip(),
        f"Link: {link}".rstrip(),
        f"Published: {published}".rstrip(),
        "",
        summary,
    ]
    if content_text and content_text != summary:
        parts.extend(["", "Content:", content_text])
    return "\n".join(parts).rstrip() + "\n"


def _openai_api_key() -> str | None:
    # Prefer the standard environment variable name.
    return os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_KEY")


def _translate_with_topic(
    title: str,
    body: str,
    *,
    model: str,
    language: str = "Russian",
    simplify: bool = False,
    timeout_s: float = 60.0,
) -> TranslationResponse:
    """
    Translate title and body to specified language, and detect topic using OpenAI structured output.
    Raises on any error; caller should handle and fallback.
    """
    api_key = _openai_api_key()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key, timeout=timeout_s)

    user_content = f"Title:\n{title}\n\nBody:\n{body}"

    simplify_instruction = ""
    if simplify:
        simplify_instruction = (
            "- Simplify the body text to make it understandable for a non-expert reader. "
            "Avoid jargon and explain complex concepts in plain language.\n"
        )

    completion = client.beta.chat.completions.parse(
        model=model,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a translator and topic classifier for academic articles.\n"
                    f"Translate the provided title and body to {language}.\n"
                    "Also determine the main topic of the article as a single English word.\n\n"
                    "Translation requirements:\n"
                    "- Output plain text only (no markdown).\n"
                    "- Preserve line breaks.\n"
                    "- Keep URLs, arXiv identifiers, code fragments, and formulas unchanged.\n"
                    f"{simplify_instruction}\n"
                    "Topic should be a single word as business domain like: physics, chemistry, biology, "
                    "math, economics, medicine, astronomy, linguistics, psychology, etc.\n"
                    "Use lowercase for topic."
                ),
            },
            {"role": "user", "content": user_content},
        ],
        response_format=TranslationResponse,
    )

    result = completion.choices[0].message.parsed
    if result is None:
        raise RuntimeError("Failed to parse structured response from OpenAI.")
    return result


def _arxiv_result_to_entry(result: arxiv.Result) -> dict[str, Any]:
    """Convert arxiv.Result to dict compatible with feedparser entry format."""
    return {
        "title": result.title,
        "link": result.entry_id,
        "published": result.published.isoformat() if result.published else "",
        "updated": result.updated.isoformat() if result.updated else "",
        "summary": result.summary,
    }


def _fetch_arxiv_search(
    search_terms: tuple[str, ...],
    max_days: int,
    max_count: int = 0,
) -> list[dict[str, Any]]:
    """
    Fetch articles from arXiv API using search terms.
    Filters by submitted date within max_days from today.
    Limits to max_count entries if > 0.
    """
    if not search_terms:
        sys.stderr.write("[WARN] No search_terms configured, skipping search.\n")
        return []

    # Build query: OR of all terms in title/abstract
    query_parts = []
    for term in search_terms:
        query_parts.append(f'ti:"{term}"')
        query_parts.append(f'abs:"{term}"')
    query = " OR ".join(query_parts)

    # Calculate date range
    now = datetime.now()
    date_from = now - timedelta(days=max_days)

    sys.stderr.write(f"[INFO] arXiv search: {query[:80]}...\n")
    sys.stderr.write(f"[INFO] Date range: {date_from.date()} to {now.date()}\n")
    if max_count > 0:
        sys.stderr.write(f"[INFO] Max count: {max_count}\n")

    # Create search - fetch more than needed to filter by date
    fetch_limit = max_count * 3 if max_count > 0 else 500
    search = arxiv.Search(
        query=query,
        max_results=fetch_limit,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    client = arxiv.Client(page_size=50, delay_seconds=1.0)
    entries: list[dict[str, Any]] = []

    for result in client.results(search):
        # Filter by date - only include if published within range
        if result.published and result.published.replace(tzinfo=None) < date_from:
            # Results are sorted by date, so we can stop early
            break
        entries.append(_arxiv_result_to_entry(result))
        # Apply max_count limit if set
        if max_count > 0 and len(entries) >= max_count:
            break

    sys.stderr.write(f"[INFO] Fetched {len(entries)} entries from arXiv\n")
    return entries


def _file_exists_in_data_dir(data_dir: Path, filename: str) -> bool:
    """Check if file exists in data_dir or any of its subdirectories."""
    # Check root
    if (data_dir / filename).exists():
        return True
    # Check subdirectories
    if data_dir.exists():
        for subdir in data_dir.iterdir():
            if subdir.is_dir() and (subdir / filename).exists():
                return True
    return False


def _entry_rendered_text(
    entry: Any,
    *,
    title_override: str | None = None,
    body_override: str | None = None,
) -> str:
    title = (title_override if title_override is not None else (entry.get("title") or "")).strip()
    link = (entry.get("link") or "").strip()
    published = (entry.get("published") or entry.get("updated") or "").strip()
    summary = (entry.get("summary") or "").strip()

    # Some feeds provide richer content list.
    content_parts: list[str] = []
    content = entry.get("content")
    if isinstance(content, list):
        for c in content:
            if isinstance(c, dict):
                v = (c.get("value") or "").strip()
                if v:
                    content_parts.append(v)
    content_text = "\n\n".join(content_parts).strip()

    parts = [
        f"Title: {title}".rstrip(),
        f"Link: {link}".rstrip(),
        f"Published: {published}".rstrip(),
        "",
    ]

    if body_override is not None:
        body = body_override.strip()
        parts.append(body)
        return "\n".join(parts).rstrip() + "\n"

    parts.append(summary)
    if content_text and content_text != summary:
        parts.extend(["", "Content:", content_text])
    return "\n".join(parts).rstrip() + "\n"


def _save_entry_content(
    entry: Any,
    data_dir: Path,
    index: int,
    *,
    translate: bool,
    translate_language: str,
    simplify: bool,
    openai_model: str,
) -> bool:
    data_dir.mkdir(parents=True, exist_ok=True)
    stem = _entry_id_for_filename(entry, index)
    filename = f"{stem}.txt"

    # Check if file already exists in data_dir or any subdirectory.
    if _file_exists_in_data_dir(data_dir, filename):
        return False

    if not translate:
        out_path = data_dir / filename
        out_path.write_text(_entry_content_text(entry), encoding="utf-8")
        return True

    # Translate only on first creation. Any errors -> fallback to English in root.
    english_text = _entry_rendered_text(entry)
    # Body part starts after the first blank line (metadata header).
    header, _, body = english_text.partition("\n\n")
    body_to_translate = body.strip() or english_text.strip()
    title_to_translate = (entry.get("title") or "").strip()

    try:
        sys.stderr.write(f"[INFO] Translating {filename}\n")
        result = _translate_with_topic(
            title=title_to_translate,
            body=body_to_translate,
            model=openai_model,
            language=translate_language,
            simplify=simplify,
        )

        # Determine output directory based on topic
        topic = result.topic.strip().lower() if result.topic else ""
        if topic:
            target_dir = data_dir / topic
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = data_dir

        out_path = target_dir / filename
        out_path.write_text(
            _entry_rendered_text(
                entry,
                title_override=result.translated_title,
                body_override=result.translated_body,
            ),
            encoding="utf-8",
        )
        sys.stderr.write(f"[INFO] Saved to {out_path.relative_to(data_dir.parent)}\n")
    except Exception as e:
        sys.stderr.write(f"[WARN] OpenAI translate failed for {filename}: {e}\n")
        out_path = data_dir / filename
        out_path.write_text(english_text, encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Fetch arXiv articles, translate, and save by topic.")
    p.add_argument("config", nargs="?", default="config.yaml", help="Path to YAML config (default: config.yaml)")
    args = p.parse_args(argv)

    config_path = Path(args.config)
    if not config_path.exists():
        raise SystemExit(f"Config file not found: {config_path}")

    settings = _settings_from_sources(config_path)

    # Fetch entries from arXiv API
    entries = _fetch_arxiv_search(
        search_terms=settings.search_terms,
        max_days=settings.max_days,
        max_count=settings.max_count,
    )

    count = 0
    saved_new = 0

    for i, entry in enumerate(entries, start=1):
        if _save_entry_content(
            entry,
            settings.data_dir,
            i,
            translate=settings.translate,
            translate_language=settings.translate_language,
            simplify=settings.simplify,
            openai_model=settings.openai_model,
        ):
            saved_new += 1
        count += 1

    sys.stderr.write(f"Processed: {count}, saved new: {saved_new}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
