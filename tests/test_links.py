import hashlib
import json
import re
import sys
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import PUBLIC_BASE, repository_link, theme_link, collection_link


class Links(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.anchors = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.anchors.append(dict(attrs))


class PublishedLinks(unittest.TestCase):
    def test_published_links_match_catalog_and_files(self):
        site = ROOT / "_site"
        catalog = json.loads((site / "index.json").read_text(encoding="utf-8"))
        source = (site / "index.html").read_text(encoding="utf-8")
        links = Links(source).anchors
        self.assertTrue((site / "launch.js").is_file())
        self.assertTrue((site / "theme-starter.zip").is_file())
        self.assertFalse(list((site / "collections").rglob("*.zip")))
        self.assertFalse(any(a.get("href", "").startswith("collections/") and
                             a["href"].endswith(".zip") for a in links))
        repo = [a for a in links if a.get("href", "").startswith("libread://theme-repo/")]
        self.assertEqual(len(repo), 1)
        self.assertEqual(repo[0]["href"], repository_link())
        u = urlsplit(repo[0]["href"])
        self.assertEqual((u.scheme, u.netloc, u.path), ("libread", "theme-repo", "/add"))
        self.assertEqual(parse_qs(u.query), {"url": [PUBLIC_BASE + "index.json"]})
        collections = json.loads((site / "collections.json").read_text(encoding="utf-8"))
        by_id = {item["id"]: item for item in catalog["themes"]}
        def verify_group(group, prefix=""):
            key = prefix + group["id"]
            expected_link = collection_link(key)
            matching = [a for a in links if a.get("href") == expected_link]
            self.assertEqual(len(matching), 1)
            parsed = urlsplit(expected_link)
            self.assertEqual((parsed.scheme, parsed.netloc, parsed.path), ("libread", "theme-collection", "/add"))
            self.assertEqual(parse_qs(parsed.query), {"url": [PUBLIC_BASE + "index.json"], "collection": [key]})
            self.assertNotIn("downloadPath", group)
            self.assertNotIn("downloadSizeBytes", group)
            if "bundlePath" in group:
                path = f"collections/{key}/themes.lrthemebundle"
                self.assertEqual(group["bundlePath"], path)
                data = (site / path).read_bytes()
                self.assertEqual(len(data), group["bundleSizeBytes"])
                self.assertEqual(hashlib.sha256(data).hexdigest(), group["bundleSha256"])
                self.assertEqual(len([a for a in links if a.get("href") == path and "download" in a]), 1)
                with zipfile.ZipFile(site / path) as archive:
                    members = json.loads(archive.read("bundle.json"))["members"]
                    self.assertCountEqual([m["id"] for m in members], group["themes"])
                    for member in members:
                        item = by_id[member["id"]]
                        self.assertEqual(member["version"], item["version"])
                        self.assertEqual(archive.read(member["path"]), (site / item["packagePath"]).read_bytes())
            for child in group.get("children", []):
                verify_group(child, key + "/")
        for group in collections["collections"]:
            verify_group(group)

        all_app = [a for a in links if a.get("href", "").startswith("libread://theme/")]
        self.assertEqual(len(all_app), 3 * len(catalog["themes"]))
        for item in catalog["themes"]:
            with self.subTest(theme=item["id"]):
                key, version = item["id"], item["version"]
                self.assertEqual(item["packagePath"], f"packages/{key}_{version}.lrthemepack")
                data = (site / item["packagePath"]).read_bytes()
                self.assertEqual(len(data), item["sizeBytes"])
                self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"])
                download_path = item.get("repositoryPath", item["packagePath"])
                self.assertEqual((site / download_path).read_bytes(), data)
                if "collection" in item:
                    # Derive the expected path independently of the publisher so
                    # the test detects missing or reordered collection segments.
                    collection = item["collection"]
                    parts = [collection["id"], *(child["id"] for child in collection.get("subcollections", []))]
                    self.assertEqual(item["repositoryPath"],
                                     "/".join(["packages", *parts, f"{key}_{version}.lrthemepack"]))
                else:
                    self.assertEqual(download_path, item["packagePath"])
                app_links = [a for a in all_app if a.get("data-download") == download_path]
                self.assertEqual(len(app_links), 3)
                for a in app_links:
                    self.assertEqual(a["href"], theme_link(item))
                    u = urlsplit(a["href"])
                    self.assertEqual((u.scheme, u.netloc, u.path), ("libread", "theme", "/add"))
                    self.assertEqual(parse_qs(u.query), {
                        "url": [PUBLIC_BASE + item["packagePath"]],
                        "sha256": [item["sha256"]],
                        "size": [str(item["sizeBytes"])],
                    })
                    self.assertNotIn("+", a["href"])
                    self.assertLessEqual(len(a["href"]), 8192)
                    self.assertRegex(urlsplit(PUBLIC_BASE + item["packagePath"]).path,
                        r"^/LibraryReader-Themes/packages/[A-Za-z0-9][A-Za-z0-9._-]{0,79}_(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.lrthemepack$")
                fallback = [a for a in links if a.get("href") == download_path and "download" in a]
                self.assertEqual(len(fallback), 1)


if __name__ == "__main__":
    unittest.main()
