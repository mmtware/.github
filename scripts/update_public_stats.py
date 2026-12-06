#!/usr/bin/env python3
"""Generate an SVG chart using public repositories only."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

ORGANIZATION = "mmtware"
API_ROOT = "https://api.github.com"
OUTPUT_FILE = Path("profile/public-stats.svg")

COLORS = [
    "#58a6ff",
    "#3fb950",
    "#d2a8ff",
    "#f0883e",
    "#f778ba",
    "#79c0ff",
]


def github_get(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "mmtware-public-profile-stats",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(url, headers=headers)

    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)

        except urllib.error.HTTPError as error:
            rate_limited = (
                error.code == 403
                and error.headers.get("X-RateLimit-Remaining") == "0"
            )

            if rate_limited and attempt < 3:
                reset = int(
                    error.headers.get(
                        "X-RateLimit-Reset",
                        int(time.time()) + 10,
                    )
                )
                delay = max(
                    1,
                    min(reset - int(time.time()), 30),
                )
                time.sleep(delay)
                continue

            raise

    raise RuntimeError(f"GitHub API request failed: {url}")


def get_public_repositories() -> list[dict]:
    repositories: list[dict] = []
    page = 1

    while True:
        url = (
            f"{API_ROOT}/orgs/{ORGANIZATION}/repos"
            f"?type=public&per_page=100&page={page}&sort=updated"
        )

        batch = github_get(url)

        if not isinstance(batch, list):
            raise RuntimeError(
                "Unexpected response while listing public repositories"
            )

        # Extra server-side and local checks keep private repositories out.
        public_batch = [
            repository
            for repository in batch
            if repository.get("private") is False
        ]

        repositories.extend(public_batch)

        if len(batch) < 100:
            return repositories

        page += 1


def get_language_totals(repositories: list[dict]) -> dict[str, int]:
    totals: dict[str, int] = {}

    for repository in repositories:
        if repository.get("private") is not False:
            continue

        languages = github_get(
            f"{API_ROOT}/repos/{ORGANIZATION}/"
            f"{repository['name']}/languages"
        )

        if not isinstance(languages, dict):
            continue

        for language, byte_count in languages.items():
            totals[language] = (
                totals.get(language, 0) + int(byte_count)
            )

    return totals


def add_text(
    x: int,
    y: int,
    value: str,
    *,
    size: int = 16,
    color: str = "#c9d1d9",
    weight: str = "400",
) -> str:
    return (
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-size="{size}" font-weight="{weight}" '
        f'font-family="-apple-system,BlinkMacSystemFont,'
        f'Segoe UI,sans-serif">'
        f"{escape(value)}</text>"
    )


def build_svg(
    repositories: list[dict],
    languages: dict[str, int],
) -> str:
    public_repository_count = len(repositories)
    total_stars = sum(
        int(repository.get("stargazers_count", 0))
        for repository in repositories
    )

    sorted_languages = sorted(
        languages.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:6]

    language_bytes = sum(
        byte_count
        for _, byte_count in sorted_languages
    )

    height = 300 + (54 * max(1, len(sorted_languages)))

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="900" height="{height}" '
            f'viewBox="0 0 900 {height}" role="img" '
            f'aria-labelledby="title desc">'
        ),
        "<title id=\"title\">MMTWARE public repository statistics</title>",
        (
            "<desc id=\"desc\">Public repository count, stars, "
            "and language composition. Private repositories are excluded.</desc>"
        ),
        f'<rect width="900" height="100%" rx="18" fill="#0d1117"/>',
        (
            f'<rect x="1" y="1" width="898" height="100%" '
            f'rx="18" fill="none" stroke="#30363d"/>'
        ),
    ]

    parts.append(
        add_text(
            34,
            48,
            "MMTWARE · PUBLIC ACTIVITY",
            size=14,
            color="#8b949e",
            weight="700",
        )
    )

    parts.append(
        add_text(
            34,
            91,
            "Public repository overview",
            size=27,
            color="#f0f6fc",
            weight="700",
        )
    )

    cards = [
        (
            34,
            "PUBLIC REPOSITORIES",
            str(public_repository_count),
            "#58a6ff",
        ),
        (
            456,
            "STARS",
            str(total_stars),
            "#e3b341",
        ),
    ]

    for x, label, value, color in cards:
        parts.append(
            f'<rect x="{x}" y="112" width="410" height="82" '
            f'rx="12" fill="#161b22" stroke="#30363d"/>'
        )
        parts.append(
            add_text(
                x + 18,
                140,
                label,
                size=12,
                color="#8b949e",
                weight="700",
            )
        )
        parts.append(
            add_text(
                x + 18,
                177,
                value,
                size=28,
                color=color,
                weight="700",
            )
        )

    parts.append(
        add_text(
            34,
            234,
            "Language composition",
            size=18,
            color="#f0f6fc",
            weight="700",
        )
    )

    if language_bytes:
        y = 273

        for index, (language, amount) in enumerate(
            sorted_languages
        ):
            percentage = amount / language_bytes * 100
            bar_width = max(
                2,
                round(500 * amount / language_bytes),
            )
            color = COLORS[index % len(COLORS)]

            parts.append(
                add_text(
                    34,
                    y + 15,
                    language,
                    size=14,*

