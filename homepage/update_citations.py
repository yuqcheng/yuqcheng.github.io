"""Build a static homepage with a dated Google Scholar citation snapshot."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html

AUTHOR = "JPFlY-UAAAAJ"
ORIGIN = "https://scholar.google.com"
ROUTE = f"/citations?user={AUTHOR}&hl=en"
AGENT = "YuqiAcademicHomepage"
START, END = "/* scholar:start */", "/* scholar:end */"
ROOT = Path(__file__).resolve().parent
STATE_NAME = "scholar-citations.json"


class NoRedirects(HTTPRedirectHandler):
    """Do not follow login, challenge or consent redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_text(url, mime):
    if urlsplit(url).scheme != "https":
        raise ValueError("Expected a secure URL.")
    request = Request(url, headers={"User-Agent": AGENT + "/1.0", "Accept": mime})
    with build_opener(NoRedirects()).open(request, timeout=25) as response:
        if response.status != 200 or response.headers.get_content_type() != mime:
            raise ValueError("Unexpected response. Keeping the previous site.")
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("The response exceeds the expected size.")
        return data.decode("utf-8-sig")


def robots_allowed(text):
    """Check the one fixed profile route. Require explicit permission, even on errors."""
    agents, groups, rules = [], [], []
    for line in text.splitlines() + ["User-agent: end-of-file"]:
        key, sep, value = line.partition("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == "user-agent":
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif agents and key in {"allow", "disallow"}:
            rules.append((key, value))
    specific = any(AGENT.lower() in names for names, _ in groups)
    target = AGENT.lower() if specific else "*"
    matches = []
    for names, directives in groups:
        if target not in names:
            continue
        for kind, pattern in directives:
            if not pattern:
                continue
            exact = pattern.endswith("$")
            path = pattern.removesuffix("$")
            if len(path) > 512 or path.count("*") > 6:
                return False
            regex = ".*".join(re.escape(part) for part in path.split("*"))
            if re.match(regex + ("$" if exact else ""), ROUTE):
                matches.append((len(path.replace("*", "")), kind == "allow"))
    return bool(matches) and max(matches)[1]


def normalized(text):
    value = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in value if c.isalnum())


def parse_profile(html_text):
    """Read the public profile's first page only. Never treat a missing count as zero."""
    if not html_text.strip():
        raise ValueError("The profile is empty.")
    doc = html.fromstring(html_text)
    name = normalized(doc.xpath('string(//*[@id="gsc_prf_in"])'))
    if name not in {"yuqicheng", "yuqicheng成宇琪", "成宇琪yuqicheng"}:
        raise ValueError("Unexpected author or an unavailable public profile.")
    result = []
    for row in doc.find_class("gsc_a_tr"):
        titles, counts = row.find_class("gsc_a_at"), row.find_class("gsc_a_ac")
        if len(titles) != 1 or len(counts) != 1:
            continue
        query = parse_qs(urlsplit(titles[0].get("href", "")).query)
        owner = query.get("user", [""])[0]
        article = query.get("citation_for_view", [""])[0]
        if (owner and owner != AUTHOR) or not article.startswith(AUTHOR + ":"):
            continue
        title = " ".join(titles[0].text_content().split())
        digits = counts[0].text_content().strip().rstrip("*").strip()
        if not title or not re.fullmatch(r"(?:[0-9]{1,9}|[0-9]{1,3}(?:,[0-9]{3}){1,2})", digits):
            continue
        links = parse_qs(urlsplit(counts[0].get("href", "")).query)
        cluster = links.get("cites", [""])[0]
        cluster = cluster if re.fullmatch(r"[0-9]{1,24}", cluster) else None
        result.append((title, int(digits.replace(",", "")), cluster))
    if not result:
        raise ValueError("No verified numeric citation counts on this profile page.")
    return result


def valid_record(record):
    if not isinstance(record, dict) or set(record) != {"count", "cluster", "updated"}:
        return False
    count, cluster = record["count"], record["cluster"]
    if type(count) is not int or not 0 <= count < 1_000_000_000:
        return False
    if cluster is not None and not (isinstance(cluster, str) and re.fullmatch(r"[0-9]{1,24}", cluster)):
        return False
    try:
        return date.fromisoformat(record["updated"]).isoformat() == record["updated"]
    except (TypeError, ValueError):
        return False


def papers(page):
    doc = html.fromstring(page)
    found = {}
    for a in doc.xpath('//*[@id="papers"]//article[@id]'):
        key, title = a.get("id"), a.xpath("string(.//h3/a)")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", key) or key in found or not normalized(title):
            raise ValueError("A publication ID or title is missing or invalid.")
        found[key] = normalized(title)
    if not found or len(found) != len(set(found.values())):
        raise ValueError("Publication titles should be unique.")
    return found


def build_snapshot(page_text, rows, previous, today):
    by_title = defaultdict(list)
    for title, count, cluster in rows:
        by_title[normalized(title)].append({"count": count, "cluster": cluster, "updated": today})
    snapshot, matched = {}, 0
    for key, title in papers(page_text).items():
        options = by_title[title]
        if len(options) == 1 and valid_record(options[0]):
            snapshot[key] = options[0]
            matched += 1
        elif valid_record(previous.get(key)):
            snapshot[key] = previous[key]
            print(f"{key}: no unique match, retained the previous reading.")
        else:
            print(f"{key}: no unique match, no badge.")
    if not matched:
        raise ValueError("No unambiguous publication matches. No site changes made.")
    print(f"Refreshed {matched} papers. {sum(v['count'] > 30 for v in snapshot.values())} visible badges.")
    return snapshot


def render_page(page_text, snapshot):
    if page_text.count(START) != 1 or page_text.count(END) != 1 or page_text.index(END) < page_text.index(START):
        raise ValueError("The citation data markers must occur exactly once, in order.")
    allowed = papers(page_text)
    if any(key not in allowed or not valid_record(value) for key, value in snapshot.items()):
        raise ValueError("Unsafe or invalid snapshot.")
    js = json.dumps(snapshot, separators=(",", ":"), sort_keys=True)
    return page_text.split(START)[0] + START + " " + js + " " + END + page_text.split(END)[1]


def read_previous(base, out, page):
    source = out / STATE_NAME
    if base:
        try:
            text = get_text(base.rstrip("/") + "/" + STATE_NAME, "application/json")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            return {}
    elif source.exists():
        text = source.read_text(encoding="utf-8")
    else:
        return {}
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("author") != AUTHOR:
        raise ValueError("Unexpected previous snapshot.")
    # Never reuse a count if the paper title at that ID has changed.
    titles = papers(page)
    saved = data["records"]
    return {k: saved[k] for k, title in titles.items()
            if data["titles"].get(k) == title and valid_record(saved.get(k))}


def build(page, out, base=None, cached_only=False):
    previous = read_previous(base, out, page)
    if cached_only:
        snapshot = previous
    else:
        rules = get_text(ORIGIN + "/robots.txt", "text/plain")
        if not robots_allowed(rules):
            raise ValueError("The profile route is not explicitly allowed. Update skipped.")
        rows = parse_profile(get_text(ORIGIN + ROUTE, "text/html"))
        today = datetime.now(timezone.utc).date().isoformat()
        snapshot = build_snapshot(page, rows, previous, today)
    rendered = render_page(page, snapshot)
    payload = {"author": AUTHOR, "titles": papers(page), "records": snapshot}
    out.mkdir(exist_ok=True, parents=True)
    for name, data in [(STATE_NAME, json.dumps(payload, indent=2, sort_keys=True) + "\n"),
                       ("index.html", rendered)]:
        tmp = out / (name + ".tmp")
        tmp.write_text(data, encoding="utf-8")
        tmp.replace(out / name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--previous-site", help="Base URL of your own published Pages site.")
    cli.add_argument("--cached-only", action="store_true", help="Build without contacting Scholar.")
    args = cli.parse_args()
    try:
        build((ROOT / "index.html").read_text(encoding="utf-8"), ROOT / "_site",
              args.previous_site, args.cached_only)
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as error:
        sys.exit(f"Build stopped. {error}")
