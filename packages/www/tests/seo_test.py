"""Validate SEO discovery artifacts in the actual static documentation build."""

from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree


DIST = Path(__file__).resolve().parents[1] / "dist"
SITE = "https://astro-icon-www-delta.vercel.app/"
SITEMAP_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class HeadMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_head = False
        self.canonicals = []
        self.verification = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif self.in_head and tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        elif self.in_head and tag == "meta" and attrs.get("name") == "google-site-verification":
            self.verification.append(attrs.get("content"))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


class SeoArtifactsTest(unittest.TestCase):
    def test_sitemap_covers_only_canonical_public_documentation(self):
        index = ElementTree.parse(DIST / "sitemap-index.xml")
        self.assertEqual(index.getroot().tag, f"{{{SITEMAP_NS['s']}}}sitemapindex")
        locations = [node.text for node in index.findall("s:sitemap/s:loc", SITEMAP_NS)]
        self.assertEqual(locations, [SITE + "sitemap-0.xml"])
        sitemap = ElementTree.parse(DIST / "sitemap-0.xml")
        self.assertEqual(sitemap.getroot().tag, f"{{{SITEMAP_NS['s']}}}urlset")
        actual = [node.text for node in sitemap.findall("s:url/s:loc", SITEMAP_NS)]
        expected = set()
        for path in DIST.rglob("index.html"):
            relative = path.parent.relative_to(DIST)
            suffix = "" if relative == Path(".") else f"{relative.as_posix()}/"
            canonical = SITE + suffix
            expected.add(canonical)
            head = HeadMetadata()
            head.feed(path.read_text(encoding="utf-8"))
            self.assertEqual(head.canonicals, [canonical], str(path))
            if not suffix:
                self.assertEqual(len(head.verification), 1)
                self.assertTrue(head.verification[0])
        self.assertTrue(expected)
        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(set(actual), expected)
        self.assertNotIn(SITE + "404/", actual)

    def test_plain_text_discovery_files(self):
        robots = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertEqual(robots, f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap-index.xml\n")
        llms = (DIST / "llms.txt").read_text(encoding="utf-8")
        self.assertTrue(llms.startswith("# Astro Icon\n"))
        self.assertNotIn("<html", llms.lower())
        links = re.findall(r"\]\((https://[^)]+)\)", llms)
        self.assertTrue(links)
        self.assertEqual(len(set(links)), len(links))
        for link in links:
            self.assertTrue(link.startswith(SITE), link)
            self.assertTrue((DIST / link.removeprefix(SITE) / "index.html").is_file(), link)
        self.assertEqual(set(links), {node.text for node in ElementTree.parse(DIST / "sitemap-0.xml").findall("s:url/s:loc", SITEMAP_NS)})


if __name__ == "__main__":
    unittest.main()
