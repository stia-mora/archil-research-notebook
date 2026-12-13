"""Fetch real, citable sources.

Primary path: the sandbox itself fetches Wikipedia (proving the sandbox
has working egress and does the legwork). Fallback: the same request from
the host process. Either way the URLs in the note are the real pages the
extracts came from.
"""

from __future__ import annotations

import json
import re
import shlex
import urllib.parse
import urllib.request

USER_AGENT = "archil-research-notebook/0.1 (hackathon demo)"


def wikipedia_url(query: str, limit: int = 4) -> str:
    if " " not in query.strip():
        # Exact-title lookup is far more reliable than search for a
        # single entity name (search ranking is flaky for e.g. "gVisor").
        params = {
            "action": "query",
            "titles": query.strip(),
            "prop": "extracts",
            "explaintext": "1",
            "redirects": "1",
            "format": "json",
        }
        return "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": str(limit),
        "prop": "extracts",
        "explaintext": "1",
        "format": "json",
    }
    return "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)


def parse_wikipedia(payload: dict, query: str = "") -> list[dict]:
    pages = (payload.get("query") or {}).get("pages") or {}
    keywords = [
        w.lower() for w in re.findall(r"[A-Za-z0-9]+", query) if len(w) > 2
    ]
    sources = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 99)):
        extract = (page.get("extract") or "").strip()
        if not extract or "(disambiguation)" in page["title"]:
            continue
        # Drop off-topic hits: the lead keyword (the topic entity) must
        # actually appear in the page, not just generic words like
        # "container" or "isolate".
        if keywords and keywords[0] not in (page["title"] + " " + extract[:6000]).lower():
            continue
        title = page["title"]
        sources.append(
            {
                "title": title,
                "url": "https://en.wikipedia.org/wiki/"
                + urllib.parse.quote(title.replace(" ", "_"), safe="()_"),
                "extract": extract[:6000],
            }
        )
    return sources


def fetch_on_host(query: str, limit: int = 4) -> list[dict]:
    req = urllib.request.Request(
        wikipedia_url(query, limit), headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return parse_wikipedia(json.load(resp), query)


_FETCH_PY = r"""
import json, sys, urllib.request
url, ua = sys.argv[1], sys.argv[2]
req = urllib.request.Request(url, headers={"User-Agent": ua})
with urllib.request.urlopen(req, timeout=30) as resp:
    sys.stdout.write(resp.read().decode("utf-8", "replace"))
"""


_STOPWORDS = {
    "how", "do", "does", "why", "what", "is", "are", "the", "a", "an",
    "and", "or", "of", "to", "in", "on", "for", "with", "they", "it",
}


def search_candidates(question: str) -> list[str]:
    """Wikipedia search ANDs its terms, so long questions match nothing.
    Try the full question first, then a keyword-reduced query."""
    keywords = [
        w[:-1] if w.lower().endswith("s") and len(w) > 4 else w
        for w in re.findall(r"[A-Za-z0-9]+", question)
        if w.lower() not in _STOPWORDS and len(w) > 2
    ]
    candidates = [question]
    if keywords:
        candidates.append(" ".join(keywords[:3]))
        candidates.append(" ".join(keywords[:2]))
        candidates.append(keywords[0])
    seen, unique = set(), []
    for c in candidates:
        if c.lower() not in seen:
            seen.add(c.lower())
            unique.append(c)
    return unique


def fetch_in_sandbox(exec_fn, query: str, limit: int = 4) -> list[dict]:
    cmd = "python3 -c {} {} {}".format(
        shlex.quote(_FETCH_PY),
        shlex.quote(wikipedia_url(query, limit)),
        shlex.quote(USER_AGENT),
    )
    return parse_wikipedia(json.loads(exec_fn(cmd)), query)
