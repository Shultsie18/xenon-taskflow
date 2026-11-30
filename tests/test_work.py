import json
from pathlib import Path
from tempfile import TemporaryDirectory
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
