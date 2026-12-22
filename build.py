"""Generate the academic homepage from content/*.md. Local builds work offline."""
import argparse
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

import mistune
from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError
from lxml import html
from markupsafe import Markup

import update_citations

ROOT = Path(__file__).resolve().parent
MD = mistune.create_markdown(escape=True)
# Publish this document only when the page links to it.
CV_ASSET = "assets/CV_Yuqi_Cheng.pdf"
CV_LINKS = {CV_ASSET, "/" + CV_ASSET}
SCHOOLS = {
    "gatech.edu": ("gt", "gatech.svg"),
    "cornell.edu": ("cornell", "cornell.png"),
    "cau.edu.cn": ("cau", "cau.png"),
}
VENUES = {
    "ICLR": "International Conference on Learning Representations",
    "WACV": "IEEE/CVF Winter Conference on Applications of Computer Vision",
    "KDD": "ACM SIGKDD Conference on Knowledge Discovery and Data Mining",
    "ICML": "International Conference on Machine Learning",
    "NeurIPS": "Advances in Neural Information Processing Systems",
    "CVPR": "IEEE/CVF Conference on Computer Vision and Pattern Recognition",
    "Nat. Commun.": "Nature Communications",
    "Commun. Biol.": "Communications Biology",
    "Brief. Bioinf.": "Briefings in Bioinformatics",
    "arXiv": "arXiv preprint",
}


def read(path):
    return path.read_text(encoding="utf-8-sig").strip()


def blocks(path):
    """Each level-two heading starts one record or one mentoring group."""
    parts = re.split(r"^##[ \t]+(.+?)\s*$", read(path), flags=re.M)
    if parts[0].strip() or len(parts) == 1:
        raise ValueError(f"{path.name} must start with a ## heading")
    return zip(parts[1::2], parts[2::2])


def entries(path, required):
    """Read one field per bullet. Only split the first colon, even in titles and URLs."""
    seen = set()
    for heading, body in blocks(path):
        context = f"{path.name} / {heading}"
        fields = {}
        for line in body.splitlines():
            if not line.strip():
                continue
            m = re.fullmatch(r"-\s+([^:]+):\s*(.+)", line.strip())
            if not m or m[1].strip() in fields:
                raise ValueError(f"{context} has an invalid or repeated field: {line}")
            fields[m[1].strip()] = m[2].strip()
        missing = required - fields.keys()
        if missing:
            raise ValueError(f"{context} is missing {', '.join(sorted(missing))}")
        key = fields["ID"]
        if not re.fullmatch("[A-Za-z0-9_-]+", key) or key in seen:
            raise ValueError(f"{context} has an invalid or duplicate ID: {key}")
        seen.add(key)
        yield heading, fields


def inline(text):
    """Allow regular inline Markdown, never raw HTML."""
    result = MD(text).strip()
    if not (result.startswith("<p>") and result.endswith("</p>") and result.count("<p>") == 1):
        raise ValueError(f"Expected one line of text: {text}")
    return Markup(result[3:-4])


def profile(path):
    heading, _, rest = read(path).partition("\n")
    name, _, chinese = heading.removeprefix("# ").partition("|")
    bio, sep, links = rest.partition("## Contact")
    if not heading.startswith("# ") or not name.strip() or not sep or not bio.strip():
        raise ValueError("about.md needs # Name, a biography, and ## Contact")
    bio = re.sub(r" (\([’']\d\d\))", "\u00a0" + r"\1", bio)
    bio = re.sub(r"(\(\d+\)) (?=\*\*)", r"\1" + "\u00a0", bio)
    doc = html.fragment_fromstring(MD(bio), create_parent="div")
    for a in doc.xpath(".//a[@href]"):
        host = urlsplit(a.get("href")).hostname or ""
        school = next((v for k, v in SCHOOLS.items() if host == k or host.endswith("." + k)), None)
        if not school or len(a):
            continue
        cls, file = school
        label = a.text_content()
        a.set("class", "school " + cls)
        a.text = None
        # Keep the emblem with the name, allow the suffix to wrap on a phone.
        span = html.Element("span", {"class": "keep"})
        image = html.Element("img", alt="", src="assets/images/" + file)
        image.tail = label.removesuffix(" University")
        span.tail = label[len(image.tail):]
        span.append(image)
        a.append(span)
    rendered = Markup("".join(html.tostring(c, encoding="unicode") for c in doc).strip())
    contacts = []
    for line in links.strip().splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"-\s+\[([^\]]+)\]\((\S+)\)", line.strip())
        if not m:
            raise ValueError(f"about.md has an invalid contact: {line}")
        contacts.append(dict(label=m[1], url=m[2]))
    return dict(name=name.strip(), chinese=chinese.strip(), bio=rendered, contacts=contacts)


def updates(path):
    for line in read(path).splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"-\s+\[(\d{4}\.(?:0[1-9]|1[0-2]))\]\s+(.+)", line.strip())
        if not m:
            raise ValueError(f"news.md expects - [YYYY.MM] Text, found {line}")
        text = str(inline(m[2])).replace(' 🎉', '&nbsp;<span aria-hidden="true">🎉</span>')
        yield m[1], Markup(text)


def research(path):
    for label, f in entries(path, {"ID"}):
        icon = f.get("Icon", "network")
        if icon not in ("network", "dna", "microscope") or f.keys() - {"ID", "Icon"}:
            raise ValueError(f"research.md / {label} expects ID and Icon (network, dna or microscope)")
        yield dict(id=f["ID"], name=label, icon=icon)


def mentoring(path):
    for section, body in blocks(path):
        people = []
        for line in body.splitlines():
            if not line.strip():
                continue
            m = re.fullmatch(r"-\s+\*\*(.+?)\*\*\s+\(([^)]+)\)(?:,\s*(.+))?", line.rstrip())
            if m:
                dates = re.fullmatch(r"(\d{4})\s*[–-]\s*(\d{4})", m[3] or "")
                people.append(dict(name=m[1], role=m[2], years=m[3],
                                   dates=dates.groups() if dates else None, degrees=[]))
                continue
            degree = re.fullmatch(r"\s+-\s+(.+)", line.rstrip())
            if not degree or not people:
                raise ValueError(f"mentoring.md / {section} has an invalid line: {line}")
            value = degree[1]
            placement = value.startswith(("→ ", "-> "))
            if placement:
                value = value.split(" ", 1)[1].strip()
            text = str(inline(value))
            text = text.replace("<em>HUST</em>", '<em><abbr title="Huazhong University of Science and Technology">HUST</abbr></em>')
            text = text.replace("(BISB)", '(<abbr title="Bioinformatics and Systems Biology">BISB</abbr>)')
            people[-1]["degrees"].append((placement, Markup(text)))
        yield section, people


def flag(fields, key):
    value = fields.get(key, "false").lower()
    if value not in ("true", "false"):
        raise ValueError(f"publications.md / {fields['ID']} needs true or false for {key}")
    return value == "true"


def publications(path, topics):
    required = {"ID", "Title", "Authors", "Venue", "Year", "Type", "Topic"}
    known = required | {"Highlight", "Forthcoming", "Full venue", "Venue note"}
    for short, f in entries(path, required):
        where = f"publications.md / {short}"
        kind, venue = f["Type"], f["Venue"]
        if kind not in ("conference", "journal", "preprint"):
            raise ValueError(f"{where} needs Type conference, journal or preprint")
        if f["Topic"] not in topics or not re.fullmatch(r"\d{4}", f["Year"]):
            raise ValueError(f"{where} needs a known Topic and a four-digit Year")
        links = [(label, url) for label, url in f.items() if label not in known]
        if not links:
            raise ValueError(f"{where} needs a publication link")
        for label, url in links:
            if not url.startswith("https://") or not urlsplit(url).hostname or re.search(r"\s", url):
                raise ValueError(f"{where} expects a valid HTTPS link for {label}")
        full = f.get("Full venue", VENUES.get(venue, venue))
        tooltip = (full + " " + f.get("Venue note", "")).strip()
        prefix = ""
        if kind == "conference":
            prefix = "To appear in " if flag(f, "Forthcoming") else "In "
            if "Full venue" not in f and venue != "NeurIPS":
                full = "Proceedings of the " + full
        if kind == "preprint" and venue == "arXiv" and "Full venue" not in f:
            m = re.search(r"arxiv\.org/abs/([\d.]+(?:v\d+)?)", f.get("arXiv", ""))
            if m:
                full += " " + m[1]
        authors = [a.strip() for a in f["Authors"].split(",")]
        if not all(authors):
            raise ValueError(f"{where} has an empty author name")
        size = "extra-long" if len(venue) >= 12 else "long" if len(venue) >= 9 else ""
        if venue == "Brief. Bioinf.":
            size = "long"
        yield dict(id=f["ID"], title=f["Title"], short=short, authors=authors,
                   stop="" if f["Title"].endswith((".", "?", "!")) else ".",
                   equal=any(a.endswith("*") for a in authors), topic=f["Topic"], kind=kind,
                   venue=venue, size=size, year=f["Year"], highlight=flag(f, "Highlight"),
                   tooltip=tooltip, prefix=prefix, citation=full,
                   url=links[0][1], links=links)


def render(root=ROOT):
    folder = root / "content"
    topics = list(research(folder / "research.md"))
    papers = list(publications(folder / "publications.md", {t["id"] for t in topics}))
    env = Environment(loader=FileSystemLoader(root), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)
    page = env.get_template("template.html").render(
        **profile(folder / "about.md"), news=list(updates(folder / "news.md")),
        topics=topics, summary=", ".join(t["name"] for t in topics),
        papers=papers, equal=any(p["equal"] for p in papers),
        mentoring=list(mentoring(folder / "mentoring.md")))
    doc = html.fromstring(page)
    ids = doc.xpath("//@id")
    if len(set(ids)) != len(ids):
        raise ValueError("A publication ID conflicts with a page element")
    for href in doc.xpath("//a/@href"):
        if href in CV_LINKS:
            continue
        if not (href.startswith(("https://", "mailto:")) or href.startswith("#") and href[1:] in ids):
            raise ValueError(f"Invalid link: {href}")
    update_citations.papers(page)
    return page


def build(root=ROOT, *, deploy=False, refresh=False, previous_site=None):
    page = render(root)
    out = root / "_site" if deploy else root
    # A checkout may still contain assets from the old Jekyll site. Publish
    # only the files referenced in the generated page and the local stylesheet.
    doc = html.fromstring(page)
    paths = set(doc.xpath("//link[@rel='stylesheet']/@href|//script/@src|//img/@src"))
    if any(href in CV_LINKS for href in doc.xpath("//a/@href")):
        paths.add(CV_ASSET)
    styles = read(root / "assets/style.css")
    for url in re.findall(r"""url\(\s*['"]?([^'")\s]+)""", styles):
        paths.add("assets/" + url)
    for name in sorted(paths):
        rel = Path(name)
        if not name.startswith("assets/") or ".." in rel.parts or not (root / rel).is_file():
            raise ValueError(f"Missing or invalid local asset: {name}")
        if deploy:
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, out / rel)
    update_citations.build(page, out, base=previous_site, cached_only=not refresh)
    print("Built", out / "index.html")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--deploy", action="store_true", help="Build the Pages directory _site/")
    cli.add_argument("--refresh", action="store_true", help="Request fresh citation counts")
    cli.add_argument("--previous-site", help="Load the prior citation snapshot from the published site")
    args = cli.parse_args()
    try:
        build(deploy=args.deploy, refresh=args.refresh, previous_site=args.previous_site)
    except (ValueError, OSError, KeyError, TemplateError) as exc:
        cli.exit(1, f"Build stopped. {exc}\n")
