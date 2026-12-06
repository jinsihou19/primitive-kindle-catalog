#!/usr/bin/env python3
"""Package the dual-device-tested armhf library for one GitHub release."""
import argparse
import base64
import csv
import hashlib
import json
import re
import stat
import subprocess
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from catalog_text import add_translation

from package import FIRMWARE, REPO, ROOT, json_text, png

WORKSPACE = ROOT.parent
NATIVE = WORKSPACE / "native-apps"
TOOLS = WORKSPACE / "primitive-launcher/tools"
ROLLOUT = NATIVE / "abi-rollout-results"
MODELS = ["KindleOasis2", "KindlePaperwhite3"]
APP_IDS = {"browser": "primitive-browser", "terminal": "primitive-terminal", "viewer": "primitive-viewer"}
SUBTITLES = {
    "agenda": "Calendar and upcoming events", "blocks": "Falling-block puzzle",
    "calculator": "Calculator and unit conversions", "cards": "Study with flashcards",
    "cascade": "Sliding-number puzzle", "chess": "Play chess on Kindle",
    "crate-shift": "Push crates to their goals", "crossword": "Fill in a crossword",
    "dictionary": "Look up words", "files": "Browse Kindle storage",
    "focus": "Time your focus sessions", "habits": "Track daily habits",
    "hello": "The original Kindle greeting app", "language-practice": "Practice a language",
    "math-practice": "Practice arithmetic", "memory-match": "Find matching cards",
    "minesweeper": "Find the mines", "music": "Browse and play your music",
    "notes": "Write and organize notes", "nonogram": "Solve a picture by clues",
    "browser": "Web browser for e-ink", "reader": "Read EPUB, PDF and other books",
    "reading-practice": "Practice reading", "ships": "Find and sink the fleet",
    "snake": "Guide the growing snake", "solitaire": "A single-player card game",
    "starship": "A space game", "sudoku": "Solve number grids",
    "switchyard": "Dispatch trains", "tasks": "Manage your to-do list",
    "terminal": "A terminal for Kindle", "2048": "Merge tiles in 2048",
    "trailcarrier": "Carry cargo along the trail", "viewer": "View local documents and images",
    "words": "Find words in the grid",
}


def git(project, *args):
    return subprocess.check_output(["git", "-C", str(project), *args])


def put(archive, path, content, mode=0o644):
    item = ZipInfo(path)
    item.create_system = 3
    item.external_attr = (stat.S_IFREG | mode) << 16
    archive.writestr(item, content, ZIP_DEFLATED)


def read_inputs():
    expected = dict(line.rstrip().split("  ", 1)[::-1] for line in
                    (ROLLOUT / "ARMHF-SHA256SUMS").read_text().splitlines())
    with (ROLLOUT / "inventory.csv").open(newline="") as source:
        apps = [row for row in csv.DictReader(source) if row["binary"]]
    if {app["binary"] for app in apps} != set(expected):
        raise ValueError("The inventory differs from the validated binary checksums.")
    for app in apps:
        if (app["oasis2_installed"], app["pw3_installed"]) != ("True", "True"):
            raise ValueError(f"Device verification is missing for {app['source']}.")
    return apps, expected


def app_icon(project, module, entry):
    for line in entry.splitlines()[:10]:
        prefix = b"# Icon: data:image/png;base64,"
        if line.startswith(prefix):
            return base64.b64decode(line[len(prefix):], validate=True)
    candidates = [
        project / "icon.png",
        TOOLS / f"assets/icons/apps/{module}.png",
        *sorted((project / "assets").glob("*-icon.png")),
    ]
    for item in candidates:
        if item.is_file() and 0 < item.stat().st_size <= 1024 * 1024:
            return item.read_bytes()
    return png("")


def archive_terminal_source(project, path):
    with ZipFile(path, "w") as bundle:
        for checkout, prefix in [(project, "native-apps/terminal"), (TOOLS, "primitive-launcher/tools")]:
            paths = git(checkout, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
            for name in sorted(set(paths.decode().split("\0"))):
                if not name or name.startswith((".github/", "docs/screenshots/")):
                    continue
                source = checkout.joinpath(name)
                if source.is_file() and not source.is_symlink():
                    put(bundle, f"{prefix}/{name}", source.read_bytes(),
                        0o755 if source.stat().st_mode & stat.S_IXUSR else 0o644)
        put(bundle, "BUILD.txt", b"With Rust, cargo-zigbuild and Zig installed:\n"
            b"cd native-apps/terminal\n"
            b"cargo zigbuild --locked --release -p kt-kindle --bin kt-terminal --target armv7-unknown-linux-musleabihf\n")


def package_app(app, checksum, bundles, tag, release_date, output, site):
    repo_name = app["source"]
    project = WORKSPACE / "primitive-app-template" if repo_name == "hello" else NATIVE / repo_name
    package = app["package"]
    binary = app["binary"]
    module = binary.split("/", 1)[0]
    entry_name = f"documents/{app['entry']}"
    app_id = APP_IDS.get(repo_name, module)
    version = re.search(r'^version\s*=\s*"(\d+\.\d+\.\d+)"',
                        (project / "Cargo.toml").read_text(), re.M).group(1)
    program = (ROLLOUT / "armhf" / binary).read_bytes()
    if (hashlib.sha256(program).hexdigest() != checksum or
        program[:6] != b"\x7fELF\x01\x01" or program[18:20] != b"\x28\x00" or
        not int.from_bytes(program[36:40], "little") & 0x400):
        raise ValueError(f"The verified armhf binary has changed: {binary}")
    archive = bundles.get(package)
    entry = archive.read(entry_name) if archive else (project / "deploy/Hello.sh").read_bytes()
    subprocess.run(["sh", "-n"], input=entry, check=True)
    title = re.search(rb"^# Name: (.+)$", entry, re.M).group(1).decode()
    payload = {}
    if archive:
        for item in archive.infolist():
            name = item.filename
            if not item.is_dir() and name.startswith(f"{module}/") and name != binary:
                mode = item.external_attr >> 16
                if stat.S_IFMT(mode) == stat.S_IFLNK:
                    raise ValueError(f"Unexpected symlink {name}")
                payload[name] = archive.read(item), 0o755 if mode & stat.S_IXUSR else 0o644
    payload[binary] = program, 0o755
    payload[entry_name] = entry, 0o755
    category = "games" if package == "games" else "utilities"
    manifest = dict(schema=1, id=app_id, dir=module, version=version, arch="armhf",
                    firmware=FIRMWARE, requires={}, files=sorted(payload), hooks=[])
    app_folder = output / app_id
    app_folder.mkdir(exist_ok=True)
    prefix = f"{app_id}-{version}"
    path = app_folder / f"{prefix}-armhf.zip"
    licence = (project / "LICENSE").read_bytes()
    is_terminal = repo_name == "terminal"
    is_browser = repo_name == "browser"
    source_url = git(project, "remote", "get-url", "origin").decode().strip().removesuffix(".git")
    notice = [line for line in (TOOLS / "LICENSE-POLYFORM").read_bytes().splitlines()
              if line.startswith(b"Required Notice:")]
    licence += b"\n" + b"\n".join(notice) + b"\n"
    installer = {}
    if is_terminal:
        corresponding = output / f"{prefix}-source.zip"
        archive_terminal_source(project, corresponding)
        source_url = f"{REPO}/releases/download/{tag}/{corresponding.name}"
        installer["INSTALL.md"] = (f"# {title}\n\nCorresponding source: {source_url}\n"
            "The linked Primitive Tools are distributed under AGPL-3.0 for this program.\n").encode()
    with ZipFile(path, "w") as bundle:
        files = {"manifest.json": json_text(manifest).encode(), "LICENSE": licence, **installer}
        docs_licence = project / "LICENSE-DOCS"
        if docs_licence.is_file():
            files["LICENSE-DOCS"] = docs_licence.read_bytes()
        for name, content in files.items():
            put(bundle, f"{prefix}/{name}", content)
        for name, (content, mode) in sorted(payload.items()):
            put(bundle, f"{prefix}/{name}", content, mode)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n")
    asset = dict(url=f"{REPO}/releases/download/{tag}/{path.name}",
                 sha256=digest, size=path.stat().st_size)
    icon = f"icons/{app_id}.png"
    (site / icon).write_bytes(app_icon(project, module, entry))
    subtitle = SUBTITLES[repo_name]
    listing_path = f"apps/{app_id}.json"
    release = dict(version=version, date=release_date,
        notes="Shared hard-float build verified on Oasis 2 and Paperwhite 3.",
        firmware=FIRMWARE, requires={}, tested_on=MODELS, assets={"armhf": asset})
    listing = dict(schema=1, id=app_id, dir=module, name=title, subtitle=subtitle,
        developer={"name": "PrimitiveOS"}, categories=[category], description=subtitle,
        repo=source_url, licence="AGPL-3.0-only" if is_terminal else "PolyForm-Noncommercial-1.0.0",
        source="hosted", icon=icon, screenshots=[],
        changes=dict(network=is_browser, stops_kindle_ui=is_browser,
                     starts_at_boot=False, root_filesystem=False, hooks=False), versions=[release])
    old_path = site / listing_path
    if old_path.exists():
        old = json.loads(old_path.read_text())
        for item in old["versions"]:
            if item["version"] == version and item["assets"] != release["assets"]:
                raise ValueError(f"Bump the version for changed bytes: {app_id} {version}")
            if item["version"] != version:
                listing["versions"].append(item)
    add_translation(listing)
    old_path.write_text(json_text(listing))
    card = dict(id=app_id, dir=module, name=title, subtitle=subtitle, categories=[category],
                icon=icon, source="hosted", latest_version=version, arch=["armhf"],
                updated_at=release_date, listing=listing_path)
    return card


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        parser.error("expected YYYY-MM-DD")
    tag = f"armhf-library-{args.date}"
    output = ROOT / "dist" / tag
    output.mkdir(parents=True, exist_ok=True)
    site = ROOT / "docs/v1"
    (site / "icons").mkdir(exist_ok=True)
    index_path = site / "index.json"
    index = json.loads(index_path.read_text())
    apps, checksums = read_inputs()
    with ExitStack() as stack:
        bundles = {name: stack.enter_context(ZipFile(NATIVE / name / "dist" /
                     f"primitive-{name}-pw3-oasis2.zip")) for name in ["games", "utilities"]}
        cards = [package_app(app, checksums[app["binary"]], bundles, tag, args.date, output, site)
                 for app in apps]
    existing = [card for card in index["apps"] if card["id"] == "primitive-store"]
    index.update(generated_at=args.date, categories=[{"id": "games", "name": "Games"},
                 {"id": "utilities", "name": "Utilities"}],
                 apps=sorted([*existing, *cards], key=lambda card: card["name"].casefold()))
    index_path.write_text(json_text(index))
    (site / "collections.json").write_text(json_text({"schema": 1, "collections": [
        {"id": "games", "title": "Games", "description": "Games for Kindle",
         "apps": [card["id"] for card in cards if "games" in card["categories"]]},
        {"id": "utilities", "title": "Utilities", "description": "Tools for Kindle",
         "apps": [card["id"] for card in cards if "utilities" in card["categories"]]},
    ]}))
    print(f"{len(cards)} verified armhf packages in {output}")


if __name__ == "__main__":
    main()
