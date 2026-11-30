"""Build the skills-only ZIP accepted by the ChatGPT workspace plugin uploader."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "work" / "plugin"
MANIFEST = ".codex-plugin/plugin.json"
SKILL = "skills/xenon-taskflow/SKILL.md"


def build(destination: Path) -> Path:
    manifest = json.loads((PLUGIN / MANIFEST).read_text(encoding="utf-8"))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if manifest["version"] != version:
        raise ValueError(f"Work manifest version must match VERSION ({version})")
    files = {
        MANIFEST: PLUGIN / MANIFEST,
        SKILL: PLUGIN / SKILL,
        "LICENSE": ROOT / "LICENSE",
    }
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / f"xenon-taskflow-work-{version}.zip"
    with NamedTemporaryFile(dir=destination, delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        with ZipFile(staging, "w") as archive:
            for name, source in sorted(files.items()):
                entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
        staging.replace(output)
    finally:
        staging.unlink(missing_ok=True)
    return output


if __name__ == "__main__":
    print(build(ROOT / "dist"))
