"""Package Taskflow for workspace installation or directory review."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "work" / "plugin"
MANIFEST = ".codex-plugin/plugin.json"
SKILL = "skills/xenon-taskflow/SKILL.md"
DIRECTORY_LISTING = ROOT / "work/directory-listing.json"
DIRECTORY_ICON = "assets/taskflow.png"


def build(destination: Path, *, directory: bool = False) -> Path:
    manifest = json.loads((PLUGIN / MANIFEST).read_text(encoding="utf-8"))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if manifest["version"] != version:
        raise ValueError(f"Work manifest version must match VERSION ({version})")
    files = {
        MANIFEST: (PLUGIN / MANIFEST).read_bytes(),
        SKILL: (PLUGIN / SKILL).read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
    }
    channel = "work"
    if directory:
        listing = json.loads(DIRECTORY_LISTING.read_text(encoding="utf-8"))
        channel, version = "directory", listing["version"]
        manifest["version"] = version
        manifest["interface"].update(listing["interface"])
        manifest["extensions"] = listing["extensions"]
        files[MANIFEST] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
        files[DIRECTORY_ICON] = (ROOT / "work/directory-assets/taskflow.png").read_bytes()
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / f"xenon-taskflow-{channel}-{version}.zip"
    with NamedTemporaryFile(dir=destination, delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        with ZipFile(staging, "w") as archive:
            for name, data in sorted(files.items()):
                entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
        staging.replace(output)
    finally:
        staging.unlink(missing_ok=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", action="store_true", help="build the public directory upload ZIP")
    print(build(ROOT / "dist", directory=parser.parse_args().directory))
