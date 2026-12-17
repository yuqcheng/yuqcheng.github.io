"""Build a static homepage with a dated Google Scholar citation snapshot."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timezone
import json
import os
from http.client import HTTPException
from pathlib import Path
import re
import sys
import unicodedata
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html
from lxml.etree import ParserError

AUTHOR = "JPFlY-UAAAAJ"
ORIGIN = "https://scholar.google.com"
ROUTE = f"/citations?user={AUTHOR}&hl=en"
AGENT = "YuqiAcademicHomepage"
AUTHOR_NAMES = {"yuqicheng", "yuqicheng成宇琪", "成宇琪yuqicheng"}
API_URL = "https://serpapi.com/search.json"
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


def cluster_id(link):
    """Keep the decimal ID only. Never embed a URL supplied by a data source."""
    if not isinstance(link, str):
        return None
    try:
        query = parse_qs(urlsplit(link).query)
    except ValueError:
        return None
    cluster = query.get("cites", [""])[0]
    return cluster if re.fullmatch(r"[0-9]{1,24}", cluster) else None


def parse_profile(html_text):
    """Read the public profile's first page only. Never treat a missing count as zero."""
    if not html_text.strip():
        raise ValueError("The profile is empty.")
    doc = html.fromstring(html_text)
    name = normalized(doc.xpath('string(//*[@id="gsc_prf_in"])'))
    if name not in AUTHOR_NAMES:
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
        cluster = cluster_id(counts[0].get("href"))
        result.append((title, int(digits.replace(",", "")), cluster))
    if not result:
        raise ValueError("No verified numeric citation counts on this profile page.")
    return result


def parse_author_api(text):
    """Parse a Google Scholar Author result from the optional SerpApi integration."""
    body = json.loads(text)
    if not isinstance(body, dict) or body.get("error"):
        raise ValueError("Provider did not return a successful author result.")
    params = body.get("search_parameters")
    author = body.get("author")
    articles = body.get("articles")
    if (not isinstance(params, dict) or params.get("engine") != "google_scholar_author"
            or params.get("author_id") != AUTHOR
            or not isinstance(author, dict) or not isinstance(author.get("name"), str)
            or normalized(author["name"]) not in AUTHOR_NAMES or not isinstance(articles, list)):
        raise ValueError("Missing or inconsistent Scholar author information.")
    rows = []
    for item in articles:
        if not isinstance(item, dict):
            continue
        article_id, title, cited = item.get("citation_id"), item.get("title"), item.get("cited_by")
        if (not isinstance(article_id, str) or not article_id.startswith(AUTHOR + ":")
                or not isinstance(title, str) or not title.strip() or not isinstance(cited, dict)):
            continue
        count = cited.get("value")
        if type(count) is int and 0 <= count < 1_000_000_000:
            rows.append((title.strip(), count, cluster_id(cited.get("link"))))
    if not rows:
        raise ValueError("No author-matched citation counts from the provider.")
    return rows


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
        raise ValueError("No unambiguous publication matches.")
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
            if exc.code == 404:
                print("Pages: no existing citation snapshot (HTTP 404).")
                return {}
            raise ValueError(f"Pages /{STATE_NAME} returned HTTP {exc.code}. "
                             "Previous counts cannot be verified. Deployment stopped.") from None
        except (OSError, HTTPException, ValueError) as exc:
            raise ValueError(f"Cannot read Pages /{STATE_NAME} ({type(exc).__name__}). "
                             "Deployment stopped to protect the saved counts.") from None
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


def report(detail, snapshot, warning=False):
    """Log only local messages, numeric statuses and counts, never URLs or response bodies."""
    visible = sum(value["count"] > 30 for value in snapshot.values())
    message = f"{detail} Saved counts: {len(snapshot)}. Visible badges (over 30): {visible}."
    print(("::warning::" if warning else "") + message, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as note:
            note.write("### Citation update\n\n" + message + "\n\n")


def refresh(page, previous):
    # The owner opts in by adding the secret to GitHub Actions. Use only one source per run.
    key = os.environ.get("SERPAPI_KEY", "").strip()
    stage = "SerpApi Google Scholar Author" if key else "Google Scholar /robots.txt"
    try:
        if key:
            query = urlencode({"engine": "google_scholar_author", "author_id": AUTHOR,
                               "hl": "en", "num": 100, "api_key": key})
            rows = parse_author_api(get_text(API_URL + "?" + query, "application/json"))
        else:
            rules = get_text(ORIGIN + "/robots.txt", "text/plain")
            if not robots_allowed(rules):
                report("Google Scholar crawler rules do not permit this request. "
                       "Keeping saved counts and dates.", previous, warning=True)
                return previous
            stage = "Google Scholar /citations"
            rows = parse_profile(get_text(ORIGIN + ROUTE, "text/html"))
        stage = "Matching publication titles"
        snapshot = build_snapshot(page, rows, previous, datetime.now(timezone.utc).date().isoformat())
    except (OSError, HTTPException, ValueError, ParserError) as exc:
        # HTTP errors may contain a query with credentials. Never print the exception itself.
        if isinstance(exc, HTTPError):
            reason = f"HTTP {exc.code}"
        elif isinstance(exc, (ValueError, ParserError)):
            reason = ("no unique title matches" if stage == "Matching publication titles"
                      else "response could not be verified")
        else:
            reason = type(exc).__name__
        hint = ("Check the SERPAPI_KEY repository secret and provider quota." if key
                else "A SERPAPI_KEY repository secret enables the optional Scholar Author provider.")
        report(f"{stage}: {reason}. No fresh counts. Keeping saved counts and dates. {hint}",
               previous, warning=True)
        return previous
    provider = "SerpApi Google Scholar Author" if key else "Google Scholar profile"
    report(f"Updated from the {provider}.", snapshot)
    return snapshot


def build(page, out, base=None, cached_only=False):
    previous = read_previous(base, out, page)
    if cached_only:
        snapshot = previous
        report("Saved counts only. Refresh was disabled for this run.", snapshot)
    else:
        snapshot = refresh(page, previous)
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
