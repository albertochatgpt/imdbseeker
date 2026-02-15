#!/usr/bin/env python3
"""IMDb trivia scraper bot.

Given a season episodes URL, this bot discovers episode pages and collects trivia
from each corresponding /trivia page.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List



@dataclass
class EpisodeTrivia:
    episode_id: str
    episode_url: str
    trivia_url: str
    episode_title: str
    trivia: List[str]
    error: str | None = None


EPISODE_ID_PATTERN = re.compile(r"/title/(tt\d+)/")


def extract_episode_urls(page, season_url: str, max_episodes: int) -> List[str]:
    page.goto(season_url, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(2_000)

    hrefs = page.eval_on_selector_all(
        "a[href*='/title/tt']",
        "els => els.map(e => e.getAttribute('href')).filter(Boolean)",
    )

    discovered: List[str] = []
    seen_ids = set()

    for href in hrefs:
        match = EPISODE_ID_PATTERN.search(href)
        if not match:
            continue
        episode_id = match.group(1)
        if episode_id == "tt9288030" or episode_id in seen_ids:
            continue

        seen_ids.add(episode_id)
        if href.startswith("http"):
            full_url = href.split("?")[0]
        else:
            full_url = f"https://www.imdb.com/title/{episode_id}/"

        discovered.append(full_url)
        if len(discovered) >= max_episodes:
            break

    return discovered


def scrape_trivia(page, episode_url: str, playwright_timeout_error) -> EpisodeTrivia:
    episode_id_match = EPISODE_ID_PATTERN.search(episode_url)
    episode_id = episode_id_match.group(1) if episode_id_match else "unknown"
    trivia_url = f"https://www.imdb.com/title/{episode_id}/trivia/?ref_=tt_ov_ql_3"

    try:
        page.goto(episode_url, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(1_500)
        episode_title = page.title().strip()

        page.goto(trivia_url, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(1_500)

        trivia_items = page.eval_on_selector_all(
            "div.ipc-html-content-inner-div",
            "els => els.map(e => e.innerText.trim()).filter(Boolean)",
        )

        cleaned = []
        seen = set()
        for item in trivia_items:
            text = " ".join(item.split())
            if len(text) < 10 or text in seen:
                continue
            seen.add(text)
            cleaned.append(text)

        return EpisodeTrivia(
            episode_id=episode_id,
            episode_url=episode_url,
            trivia_url=trivia_url,
            episode_title=episode_title,
            trivia=cleaned,
            error=None,
        )
    except playwright_timeout_error as exc:
        return EpisodeTrivia(
            episode_id=episode_id,
            episode_url=episode_url,
            trivia_url=trivia_url,
            episode_title="",
            trivia=[],
            error=f"Timeout while loading IMDb pages: {exc}",
        )
    except Exception as exc:  # noqa: BLE001
        return EpisodeTrivia(
            episode_id=episode_id,
            episode_url=episode_url,
            trivia_url=trivia_url,
            episode_title="",
            trivia=[],
            error=str(exc),
        )


def write_markdown(results: List[EpisodeTrivia], output_path: Path) -> None:
    lines = ["# IMDb Trivia Report", ""]

    for i, result in enumerate(results, start=1):
        lines.append(f"## {i}. {result.episode_title or result.episode_id}")
        lines.append(f"- Episode URL: {result.episode_url}")
        lines.append(f"- Trivia URL: {result.trivia_url}")

        if result.error:
            lines.append(f"- Error: {result.error}")
        elif not result.trivia:
            lines.append("- Trivia: No trivia entries found.")
        else:
            lines.append("- Trivia:")
            for idx, trivia in enumerate(result.trivia, start=1):
                lines.append(f"  {idx}. {trivia}")

        lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape IMDb episode trivia.")
    parser.add_argument(
        "--season-url",
        default="https://www.imdb.com/title/tt9288030/episodes/?season=3&ref_=ttep",
        help="IMDb season page URL.",
    )
    parser.add_argument(
        "--max-episodes",
        type=int,
        default=8,
        help="Maximum number of episode links to inspect.",
    )
    parser.add_argument(
        "--output-dir",
        default="reports",
        help="Output directory for generated report files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from playwright.sync_api import TimeoutError as playwright_timeout_error
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SystemExit(
            "Playwright is not installed. Run: pip install -r requirements.txt && playwright install chromium"
        ) from exc

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            )
        )
        page = context.new_page()

        episode_urls = extract_episode_urls(page, args.season_url, args.max_episodes)
        results = [scrape_trivia(page, episode_url, playwright_timeout_error) for episode_url in episode_urls]

        browser.close()

    json_path = output_dir / "imdb_trivia_report.json"
    md_path = output_dir / "imdb_trivia_report.md"

    json_path.write_text(
        json.dumps([asdict(result) for result in results], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    write_markdown(results, md_path)

    print(f"Processed episodes: {len(results)}")
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == "__main__":
    main()
