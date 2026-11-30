import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import unittest
from zipfile import ZipFile

from work import package


class WorkDistributionTests(unittest.TestCase):
    def test_archive_is_reproducible_and_contains_only_the_published_skill(self):
        with TemporaryDirectory() as directory:
            archive = package.build(Path(directory))
            first = archive.read_bytes()
            self.assertEqual(first, package.build(Path(directory)).read_bytes())
            with ZipFile(archive) as contents:
                self.assertIsNone(contents.testzip())
                self.assertEqual(set(contents.namelist()), {
                    package.MANIFEST, package.SKILL, "LICENSE",
                })
                for name in (package.MANIFEST, package.SKILL):
                    self.assertEqual(contents.read(name), (package.PLUGIN / name).read_bytes())
                self.assertEqual(contents.read("LICENSE"), (package.ROOT / "LICENSE").read_bytes())

    def test_directory_bundle_packages_icon_and_keeps_existing_skill_identity(self):
        native = json.loads((package.PLUGIN / package.MANIFEST).read_text())
        with TemporaryDirectory() as directory:
            archive = package.build(Path(directory), directory=True)
            original = archive.read_bytes()
            self.assertEqual(original, package.build(Path(directory), directory=True).read_bytes())
            with ZipFile(archive) as contents:
                self.assertIsNone(contents.testzip())
                self.assertEqual(set(contents.namelist()), {
                    package.MANIFEST, package.SKILL, package.DIRECTORY_ICON, "LICENSE",
                })
                manifest = json.loads(contents.read(package.MANIFEST))
                self.assertEqual(manifest["name"], native["name"])
                self.assertEqual(contents.read(package.SKILL), (package.PLUGIN / package.SKILL).read_bytes())
                self.assertEqual(archive.name, f"xenon-taskflow-directory-{manifest['version']}.zip")
                for field in ("mcpServers", "apps", "hooks"):
                    self.assertNotIn(field, manifest)
                listing = manifest["interface"]
                for field, limit in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000)):
                    self.assertTrue(0 < len(listing[field]) <= limit)
                self.assertEqual(listing["category"], "Productivity")
                for field in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
                    url = urlsplit(listing[field])
                    self.assertEqual(url.scheme, "https")
                    self.assertEqual(url.hostname, "github.com")
                    self.assertIsNone(url.username)
                prompts = listing["defaultPrompt"]
                self.assertEqual(len(prompts), len(set(prompts)))
                self.assertTrue(1 <= len(prompts) <= 3 and all(0 < len(p) <= 128 for p in prompts))
                for field, minimum in (("logo", 256), ("composerIcon", 48)):
                    icon = contents.read(listing[field].removeprefix("./"))
                    self.assertEqual(icon[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                    width, height = struct.unpack(">II", icon[16:24])
                    self.assertEqual(width, height)
                    self.assertGreaterEqual(width, minimum)
                    self.assertLessEqual(len(icon), 5 * 1024 * 1024)
                review = manifest["extensions"]["com.openai"]["review"]
                self.assertIs(review["commerce"], False)
                self.assertTrue(review["prompts"])
                self.assertNotIn("test_cases", review)

    def test_catalog_resolves_to_a_skills_only_plugin(self):
        catalog = json.loads((package.ROOT / ".agents/plugins/marketplace.json").read_text())
        entry = next(item for item in catalog["plugins"] if item["name"] == "xenon-taskflow-work")
        self.assertEqual(entry["source"]["source"], "local")
        self.assertEqual((package.ROOT / entry["source"]["path"]).resolve(), package.PLUGIN)
        self.assertEqual(entry["policy"]["installation"], "AVAILABLE")
        manifest = json.loads((package.PLUGIN / package.MANIFEST).read_text())
        self.assertEqual(manifest["name"], entry["name"])
        self.assertEqual(manifest["skills"].strip("./"), "skills")
        for field in ("hooks", "mcpServers", "apps"):
            self.assertNotIn(field, manifest)
        for field in ("displayName", "shortDescription", "developerName", "longDescription"):
            self.assertTrue(manifest["interface"][field].strip())
        skill = (package.PLUGIN / package.SKILL).read_text()
        self.assertTrue(skill.startswith("---\nname: xenon-taskflow\ndescription: "))
        self.assertTrue(skill.split("\n---\n", 1)[1].strip())

    def test_all_presets_fit_free_custom_instructions_and_match_the_release(self):
        version = (package.ROOT / "VERSION").read_text().strip()
        for plan in ("free", "plus", "pro"):
            with self.subTest(plan=plan):
                preset = (package.ROOT / "work" / f"{plan}.txt").read_text()
                self.assertLessEqual(len(preset), 1500)
                self.assertEqual(preset.splitlines()[0], f"Xenon Taskflow {version} ({plan.title()})")
                self.assertEqual(preset.splitlines()[-1], "End Xenon Taskflow")
