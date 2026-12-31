import json
import io
import hashlib
import zipfile
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import release_package_path, release_records, stored_package_path, catalog_package_fields, collection_index, render, create_theme_bundle, create_mixed_theme_bundle, publish_theme_bundles, BundleUnavailable


def record(version="1.0.0", key="AIS.Nord"):
    return dict(id=key, version=version, minimumAppVersion="0.9.3-preview.1",
                author="Test", license="MIT", changelog="Test",
                sizeBytes=1, sha256="a" * 64)


class PackagePaths(unittest.TestCase):
    def test_flat_path(self):
        self.assertEqual(release_package_path(Path("."), "AIS.Nord", "1.0.0"),
                         "packages/AIS.Nord_1.0.0.lrthemepack")

    def test_release_histories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "releases"
            folder.mkdir()
            path = folder / "AIS.Nord_Releases.json"
            def write(records):
                path.write_text(json.dumps(dict(schemaVersion=1, id="AIS.Nord", releases=records)),
                                encoding="utf-8")
            write([record(), record("1.1.0")])
            self.assertEqual([r["version"] for r in release_records(root)], ["1.0.0", "1.1.0"])
            for invalid in ([record(), record()], [record(key="other")], []):
                with self.subTest(invalid=invalid):
                    write(invalid)
                    with self.assertRaises(Exception):
                        release_records(root)
            write([record()])
            path.rename(folder / "wrong_Releases.json")
            with self.assertRaises(ValueError):
                release_records(root)


    def test_nested_storage_preserves_compatibility_alias(self):
        collection = dict(id="Doki", name="Doki Theme Collection", description="Colour palettes")
        release = dict(record(), collection=collection)
        self.assertEqual(stored_package_path(release), "packages/Doki/AIS.Nord_1.0.0.lrthemepack")
        self.assertEqual(catalog_package_fields(release), dict(
            packagePath="packages/AIS.Nord_1.0.0.lrthemepack",
            repositoryPath="packages/Doki/AIS.Nord_1.0.0.lrthemepack", collection=collection))
        self.assertEqual(stored_package_path(record()), "packages/AIS.Nord_1.0.0.lrthemepack")
        for invalid in ("../Doki", "Doki/other", "Doki\\other", "%2e", "NUL", "Doki."):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    stored_package_path(dict(release, collection=dict(collection, id=invalid)))

    def test_latest_collection_members_and_gallery(self):
        collection = dict(id="Doki", name="Doki <Themes>", description="Colour palettes")
        release = dict(record("1.1.0"), collection=collection)
        item = dict(release, **catalog_package_fields(release), name="Nord", description="Test",
                    packageSchemaVersion=1, backgroundCount=0, supportedHosts=["windows"])
        catalog = dict(sourceId="test", sequence=2, themes=[item])
        index = collection_index([record(), release], catalog)
        self.assertEqual(index["collections"][0]["themes"], ["AIS.Nord"])
        page = render(catalog, collections=index)
        self.assertIn('id="collection-Doki"', page)
        self.assertIn("Doki &lt;Themes&gt;", page)
        self.assertIn('href="packages/Doki/AIS.Nord_1.1.0.lrthemepack"', page)
        self.assertIn("packages%2FAIS.Nord_1.1.0.lrthemepack", page)
        other = dict(record(key="other"), collection=dict(collection, name="Other"))
        catalog["themes"].append(other)
        with self.assertRaises(ValueError):
            collection_index([release, other], catalog)


    def test_hierarchy_and_individual_links(self):
        root = dict(id="Doki", name="Doki")
        franxx = dict(id="Franxx", name="Darling in the Franxx")
        rezero = dict(id="ReZero", name="Re:Zero")
        records = [dict(record(key="doki.hiro"), collection=dict(root, subcollections=[franxx])),
                   dict(record(key="doki.rem"), collection=dict(root, subcollections=[rezero]))]
        items = [dict(r, **catalog_package_fields(r), name=r["id"], description="Test",
                      packageSchemaVersion=1, backgroundCount=0, supportedHosts=["windows"]) for r in records]
        catalog = dict(sourceId="test", sequence=2, themes=items)
        index = collection_index(records, catalog)
        group = index["collections"][0]
        self.assertEqual(group["themes"], ["doki.hiro", "doki.rem"])
        self.assertEqual(group["children"][0]["themes"], ["doki.hiro"])
        self.assertEqual(stored_package_path(records[0]), "packages/Doki/Franxx/doki.hiro_1.0.0.lrthemepack")
        page = render(catalog, collections=index)
        self.assertIn('id="collection-Doki/Franxx"', page)
        self.assertIn("Whole-collection bundle unavailable", page)
        self.assertNotIn("themes.zip", page)
        self.assertEqual(page.count('href="packages/Doki/Franxx/doki.hiro_1.0.0.lrthemepack"'), 1)
        for child in (dict(id="../escape", name="Bad"), dict(id="Franxx", name="Bad", subcollections=[])):
            with self.assertRaises(ValueError):
                stored_package_path(dict(records[0], collection=dict(root, subcollections=[child])))


    def test_installable_bundle_preserves_exact_packages_and_group_membership(self):
        def member(key, series):
            manifest = dict(schemaVersion=1, id=key, name=key, version="1.0.0", author="Test")
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr("manifest.json", json.dumps(manifest).encode())
            data = buffer.getvalue()
            release = dict(record(key=key), sizeBytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                           collection=dict(id="Doki", name="Doki", subcollections=[dict(id=series, name=series)]))
            item = dict(release, **catalog_package_fields(release), name=key, description="Test",
                        packageSchemaVersion=1, backgroundCount=0, supportedHosts=["windows"])
            return release, item, data

        pairs = [member("test.hiro", "Franxx"), member("test.rem", "ReZero")]
        catalog = dict(sourceId="test", sequence=2, themes=[item for _, item, _ in pairs])
        index = collection_index([release for release, _, _ in pairs], catalog)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for _, item, data in pairs:
                path = output / item["repositoryPath"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            publish_theme_bundles(output, catalog, index, {"test.hiro": ["external.parent"]})
            group = index["collections"][0]
            self.assertEqual(group["bundleRequires"], ["external.parent"])
            data = (output / group["bundlePath"]).read_bytes()
            self.assertEqual(group["bundleSizeBytes"], len(data))
            self.assertEqual(group["bundleSha256"], hashlib.sha256(data).hexdigest())
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                descriptor = json.loads(archive.read("bundle.json"))
                self.assertEqual(descriptor["schemaVersion"], 1)
                self.assertEqual(descriptor["name"], "Doki")
                self.assertEqual([m["id"] for m in descriptor["members"]], ["test.hiro", "test.rem"])
                self.assertEqual(set(archive.namelist()), {"bundle.json", *(m["path"] for m in descriptor["members"])})
                for m, (_, _, expected) in zip(descriptor["members"], pairs):
                    self.assertEqual(archive.read(m["path"]), expected)
                    self.assertEqual(m["sha256"], hashlib.sha256(expected).hexdigest())
            child = group["children"][0]
            with zipfile.ZipFile(output / child["bundlePath"]) as archive:
                self.assertEqual([m["id"] for m in json.loads(archive.read("bundle.json"))["members"]], ["test.hiro"])
            page = render(catalog, collections=index)
            self.assertIn('href="collections/Doki/themes.lrthemebundle"', page)
            self.assertIn('href="collections/Doki/Franxx/themes.lrthemebundle"', page)
            self.assertNotIn("themes.zip", page)
            self.assertFalse(list(output.rglob("themes.zip")))
            self.assertNotIn("downloadPath", group)
            self.assertNotIn("downloadSizeBytes", group)
            entries = [(release, original) for release, _, original in pairs]
            self.assertEqual(create_theme_bundle("Doki", reversed(entries)), data)
            with self.assertRaises(ValueError):
                create_theme_bundle("Doki", entries + entries[:1])
            with self.assertRaises(ValueError):
                create_theme_bundle("Doki", [(entries[0][0], entries[0][1] + b"x")])
            with self.assertRaises(BundleUnavailable):
                create_theme_bundle("Empty", [])


    def test_mixed_bundle_schema_and_icon_only_bytes(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none"><g stroke="currentColor"><rect x="5" y="5" width="22" height="22"/></g></svg>'
        icon = json.dumps(dict(schemaVersion=1, id="test.icons", name="Test icons",
                               icons={"nav_library": svg})).encode("utf-8")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", json.dumps(dict(schemaVersion=1, id="test.theme",
                name="Theme", version="1.0.0", author="Test")).encode("utf-8"))
        theme = buffer.getvalue()
        release = dict(record(key="test.theme"), sizeBytes=len(theme), sha256=hashlib.sha256(theme).hexdigest())
        for members in ([], [(release, theme)]):
            data = create_mixed_theme_bundle("Appearance", members, [icon])
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                descriptor = json.loads(archive.read("bundle.json"))
                self.assertEqual(descriptor["schemaVersion"], 2)
                self.assertEqual(len(descriptor["members"]), len(members) + 1)
                self.assertEqual(descriptor["members"][-1], dict(kind="icon", id="test.icons",
                    path="icons/test.icons.lriconpack", sizeBytes=len(icon), sha256=hashlib.sha256(icon).hexdigest()))
                self.assertEqual(archive.read("icons/test.icons.lriconpack"), icon)
                if members:
                    self.assertEqual(descriptor["members"][0]["kind"], "theme")
                    self.assertEqual(archive.read("packages/test.theme_1.0.0.lrthemepack"), theme)
            self.assertEqual(create_mixed_theme_bundle("Appearance", members, [icon]), data)
        with self.assertRaises(ValueError):
            create_mixed_theme_bundle("Duplicate", [], [icon, icon])
        with self.assertRaises(ValueError):
            create_mixed_theme_bundle("Invalid", [], [b"{}"])
