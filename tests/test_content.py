"""Check editable content, template markup, and the Markdown-to-Pages pipeline."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import shutil

from lxml import html

import build
import update_citations as sync

PAPER = """## Atlas

- ID: atlas-demo
- Title: An Example: Teams & Decisions
- Authors: Ada Example, Yuqi Cheng*, Alex Student*
- Venue: ICML
- Year: 2028
- Type: conference
- Topic: agents
- Highlight: true
- OpenReview: https://example.org/paper?id=17
- Code: https://example.org/code
"""


class MarkdownTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.content = self.root / "content"
        self.content.mkdir()
        shutil.copyfile(build.ROOT / "template.html", self.root / "template.html")
        shutil.copytree(build.ROOT / "assets", self.root / "assets")
        self.write("about", "# Yuqi Cheng | 成宇琪\n\n[Cornell University](https://www.cornell.edu/)\n\n"
                            "## Contact\n- [Email](mailto:example@example.org)")
        self.write("news", "- [2027.10] The **first** item.")
        self.write("research", "## Agents\n- ID: agents\n- Icon: network")
        self.write("publications", PAPER)
        self.write("mentoring", "## Current\n\n- **Example Person** (RA)\n  - B.S. @ *School* (CS)")

    def write(self, name, text):
        (self.content / (name + ".md")).write_text(text, encoding="utf-8")

    def test_one_entry_drives_both_sections(self):
        doc = html.fromstring(build.render(self.root))
        article = doc.get_element_by_id("atlas-demo")
        self.assertEqual(article.xpath("string(.//h3/a)"), "An Example: Teams & Decisions")
        self.assertEqual(article.xpath("string(.//p/strong)"), "Yuqi Cheng*")
        self.assertEqual(article.get("data-area"), "agents")
        self.assertEqual(article.get("data-kind"), "conference")
        self.assertIn("International Conference on Machine Learning", article.xpath("string(.//cite)"))
        self.assertEqual(doc.xpath('//div[@class="topic-links"]//a/@href'), ["#atlas-demo"])
        self.assertEqual(doc.xpath('//div[@class="topic-links"]//small/text()'), ["(ICML’28)"])
        self.assertEqual(article.xpath('.//div[@class="links"]/a/text()'), ["[OpenReview]", "[Code]"])
        self.assertFalse(doc.xpath('//p[@class="equal"]/@hidden'))
        self.write("publications", PAPER.replace("Highlight: true", "Highlight: false"))
        doc = html.fromstring(build.render(self.root))
        self.assertFalse(doc.xpath('//div[@class="topic-links"]//a'))
        self.assertEqual(len(doc.xpath('//article')), 1)

    def test_content_edit_keeps_snapshot_and_static_assets(self):
        before = build.render(self.root)
        record = {"count": 31, "cluster": "123", "updated": "2026-01-02"}
        snapshot = {"author": sync.AUTHOR, "titles": sync.papers(before), "records": {"atlas-demo": record}}
        self.write("news", "- [2028.01] New **announcement**. 🎉\n- [2027.10] Earlier update.")
        self.write("publications", PAPER + "\n" + PAPER.replace("atlas-demo", "other").replace(
            "Teams & Decisions", "Another Topic").replace("## Atlas", "## Second"))
        with patch("update_citations.get_text", return_value=json.dumps(snapshot)) as get:
            build.build(self.root, deploy=True, previous_site="https://example.org")
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.args[0], "https://example.org/scholar-citations.json")
        out = self.root / "_site"
        doc = html.fromstring((out / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(len(doc.xpath('//article')), 2)
        self.assertEqual(doc.xpath('//li/strong/text()'), ["announcement"])
        self.assertEqual(doc.xpath('//li/time/@datetime'), ["2028-01", "2027-10"])
        self.assertEqual(json.loads(doc.get_element_by_id("scholar-data").text), snapshot["records"])
        self.assertEqual(json.loads((out / sync.STATE_NAME).read_text())["records"], snapshot["records"])
        self.assertFalse(doc.xpath('//style|//script[not(@src) and not(@type="application/json")]'))
        for path in doc.xpath('//img/@src|//link/@href|//script/@src'):
            self.assertTrue((out / path).is_file(), path)
        self.assertFalse((out / "content").exists())

    def test_edit_people_and_research(self):
        self.write("research", "## Revised topic\n- ID: agents\n- Icon: microscope")
        self.write("mentoring", "## Alumni\n- **A. Student** (RA), 2025–2026\n  - → Ph.D. @ *School*")
        doc = html.fromstring(build.render(self.root))
        self.assertEqual(doc.xpath('//div[@class="topic"]/h3/text()'), ["Revised topic"])
        self.assertEqual(doc.xpath('//dt/strong/text()'), ["A. Student"])
        self.assertEqual(doc.xpath('//span[@class="placement"]/em/text()'), ["School"])
        self.assertEqual(doc.xpath('//a[@class="school cornell"]//img/@src'), ["assets/images/cornell.png"])

    def test_bad_record_cannot_overwrite_previous_page(self):
        build.build(self.root)
        original = (self.root / "index.html").read_bytes()
        for bad in [PAPER + "\n" + PAPER, PAPER.replace("Topic: agents", "Topic: typo"),
                    PAPER.replace("Highlight: true", "Highlight: yes"), PAPER.replace("2028", "28"),
                    PAPER.replace("https://example.org/code", "javascript:void(0)")]:
            self.write("publications", bad)
            with self.assertRaises(ValueError):
                build.build(self.root)
            self.assertEqual((self.root / "index.html").read_bytes(), original)
