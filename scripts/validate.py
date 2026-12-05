#!/usr/bin/env python3
"""Validate README formatting, policy hygiene, duplicate URLs, and live core links."""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"

LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
# Official gov / WAF-protected domains that block headless CI user agents with 403/429
WAF_TOLERANT_HOSTS = {
    "www.bls.gov",
    "data.worldbank.org",
    "u.ae",
    "www.incometax.gov.in",
    "www.epfindia.gov.in",
    "www.irs.gov",
    "www.iras.gov.sg",
    "www.bmf-steuerrechner.de",
    "www.numbeo.com",
    "www.levels.fyi",
}
# Skip badge/self-repo links that may still be propagating or are dynamic badges
SKIP_HTTP_PREFIXES = (
    "https://img.shields.io/",
    "https://awesome.re",
    "https://github.com/Tivrin/awesome-career-calculators-and-tools/actions",
)


def check_url(url: str) -> tuple[bool, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; TivrinAwesomeValidator/1.0; +https://tivrin.com)",
            "Accept": "text/html,application/json,*/*",
        },
    )
    host = url.split("/")[2].lower()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if 200 <= resp.status < 400:
                return True, f"{resp.status}"
            return False, f"HTTP {resp.status}"
    except urllib.error.HTTPError as err:
        if err.code in (403, 429) and host in WAF_TOLERANT_HOSTS:
            return True, f"HTTP {err.code} (WAF-protected allowlisted host)"
        return False, f"HTTP {err.code}"
    except Exception as exc:
        if host in WAF_TOLERANT_HOSTS:
            return True, f"WAF/TLS note ({exc})"
        return False, str(exc)


def main() -> None:
    text = README.read_text(encoding="utf-8")

    # 1. Policy & formatting hygiene
    assert "?utm_" not in text and "&utm_" not in text, "Tracking query params are forbidden"

    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert len(headings) >= 8, f"Expected >= 8 sections, found {len(headings)}"

    # 2. Extract and deduplicate list links
    matches = LINK_RE.findall(text)
    assert len(matches) >= 35, f"Expected >= 35 curated links, found {len(matches)}"

    seen: set[str] = set()
    duplicates: list[str] = []
    entry_urls: list[str] = []
    for label, url in matches:
        assert url.startswith("https://"), f"Non-HTTPS link forbidden: {url}"
        if any(url.startswith(p) for p in SKIP_HTTP_PREFIXES):
            continue
        if url in seen:
            duplicates.append(url)
        seen.add(url)
        entry_urls.append(url)

    assert not duplicates, f"Duplicate URLs found: {duplicates}"

    # 3. Live HTTP verification (skip with --offline for pre-publish local checks)
    if "--offline" not in sys.argv:
        failures: list[tuple[str, str]] = []
        for url in entry_urls:
            ok, info = check_url(url)
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {url} -> {info}")
            if not ok:
                failures.append((url, info))
        if failures:
            raise SystemExit(f"Link validation failed for {len(failures)} URL(s): {failures}")

    print(f"OK: Validated {len(entry_urls)} unique HTTPS entries across {len(headings)} sections.")


if __name__ == "__main__":
    main()
