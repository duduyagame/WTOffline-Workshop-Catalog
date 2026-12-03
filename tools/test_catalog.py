"""Offline checks for approved snapshots, GitHub release selection, and ZIP inspection."""
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
import zipfile

import build_catalog as c


def archive(manifest='{"format":1,"id":"test.mod","name":"Test","author":"ModMaker","api_version":"1","version":"1.0.0"}', extras=(), root=""):
    fp = io.BytesIO()
    with zipfile.ZipFile(fp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(root + "mod.jsonc", manifest)
        for name, data in extras:
            z.writestr(name, data)
    return fp.getvalue()


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.approved = dict(id="test.mod", name="Test", description="示例说明", usage="Enable it", repo="https://github.com/TestOrg/Mod",
                             repositoryId=123, assetPattern="release-{version}.zip", tags=["missions"], photos=[], posterId="", issue=4)
        self.project = {"private": False, "id": 123, "full_name": "TestOrg/Mod"}
        self.raw = archive()
        self.release = {"draft": False, "prerelease": False, "tag_name": "v1.0.0", "published_at": "2026-03-07T01:02:03Z",
                        "assets": [{"name": "release-1.0.0.zip", "state": "uploaded", "size": len(self.raw),
                                    "digest": "sha256:" + hashlib.sha256(self.raw).hexdigest(),
                                    "browser_download_url": self.approved["repo"] + "/releases/download/v1.0.0/release-1.0.0.zip"}]}

    def resolve(self, old=None):
        def lookup(repo, suffix=""):
            return self.release if suffix else self.project
        def inspect(record):
            c.verify_zip(io.BytesIO(self.raw), record["id"], record["version"])
        return c.resolve(self.approved, old, lookup, inspect)

    def test_good_release(self):
        record = self.resolve()
        self.assertEqual(self.resolve(record), record)
        self.assertEqual(record["version"], "1.0.0")
        self.assertEqual(record["asset"]["sha256"], hashlib.sha256(self.raw).hexdigest())

    def test_edited_same_tag_and_downgrade(self):
        record = self.resolve()
        wrong = copy.deepcopy(record)
        wrong["asset"]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            self.resolve(wrong)
        record["version"] = "2.0.0"
        with self.assertRaises(ValueError):
            self.resolve(record)

    def test_unstable_release_and_origin(self):
        for key, value in (("draft", True), ("prerelease", True), ("tag_name", "v2.0.0-beta.1")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.release_record(self.approved, self.project, dict(self.release, **{key: value}))
        for project in (dict(self.project, private=True), dict(self.project, id=999), dict(self.project, full_name="Other/Mod")):
            with self.assertRaises(ValueError):
                c.release_record(self.approved, project, self.release)
        for key, val in (("size", 0), ("digest", None), ("state", "new"), ("browser_download_url", "https://example.com/pack.zip")):
            amended = dict(self.release, assets=[dict(self.release["assets"][0], **{key: val})])
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.release_record(self.approved, self.project, amended)
        for assets in ([], self.release["assets"] * 2):
            with self.assertRaises(ValueError):
                c.release_record(self.approved, self.project, dict(self.release, assets=assets))
        huge = dict(self.approved, assetPattern="m"*123 + "{version}.zip")
        with self.assertRaisesRegex(ValueError, "exceeds client limit"):
            c.release_record(huge, self.project, dict(self.release, tag_name="v999999999.999999999.999999999"))

    def test_strict_snapshot(self):
        self.assertEqual(c.validate_snapshot(self.approved, "test.mod"), self.approved)
        self.assertEqual(len(c.POSTERS), 50)
        for key, value in (("repo","https://github.com/owner/repo?x"), ("assetPattern","*.zip"), ("id","CON"),
                           ("photos", ["file:///C:/Users/screenshot.png"]), ("photos",["https://example.com/photo.jpg"]),
                           ("tags", ["missions","missions"]), ("repositoryId", True), ("tags", ["made-up"]), ("posterId", "bad")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_snapshot(dict(self.approved, **{key: value}), "test.mod")

    def test_duplicate_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            for id_ in ("test.mod", "another.mod"):
                Path(tmp, id_+".json").write_text(json.dumps(dict(self.approved, id=id_)),encoding="utf-8")
            with self.assertRaises(ValueError):
                c.snapshots(Path(tmp))

    def test_archive_shape_and_comments(self):
        data = archive('{\n // sample\n "format":1,"id":"test.mod","name":{"en":"Test"},"author":"ModMaker","api_version":"1","version":"1.0.0","description":"https://example.org/a,b"/* ok */}', [("top/a.ts", "text")], root="top/")
        c.verify_zip(io.BytesIO(data), "test.mod", "1.0.0")
        for manifest in ('{"id":"another.mod","version":"1.0.0"}', '{"id":"test.mod","version":"2.0.0"}','{"id":"x","id":"test.mod","version":"1.0.0"}'):
            with self.assertRaises(ValueError):
                c.verify_zip(io.BytesIO(archive(manifest)), "test.mod", "1.0.0")
        # zipfile normalizes backslash on Windows when writing fixtures.
        self.assertFalse(c.safe_component("dir\\file"))
        for name in ("../escape", "nul.txt", "folder/A.ExE", "worker.PS1", "x/mod.jsonc", "trailing."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                c.verify_zip(io.BytesIO(archive(extras=[(name,"")])), "test.mod", "1.0.0")
        with self.assertRaises(ValueError):
            c.verify_zip(io.BytesIO(archive(extras=[("elsewhere/data", "")], root="top/")), "test.mod", "1.0.0")

    def test_transient_error_delist_and_unreviewed(self):
        old = self.resolve()
        def fail(*args):
            raise OSError()
        current = {"schema":1,"mods":[old]}
        self.assertEqual(c.build([], current, fail), {"schema":1,"mods":[]})
        self.assertEqual(c.build([self.approved], current, fail), current)
        changed = dict(self.approved, repo="https://github.com/New/Name")
        self.assertEqual(c.build([changed], current, fail)["mods"], [])
        self.assertEqual(c.build([self.approved], {"schema":1,"mods":[]}, fail)["mods"], [])

    def test_zip_bytes_never_executed(self):
        # Even the approved TS module is treated as data by the indexer.
        c.verify_zip(io.BytesIO(archive(extras=[("server/main.ts", "throw Error('do not run')")])), "test.mod", "1.0.0")
