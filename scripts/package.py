#!/usr/bin/env python3
"""Write one compatible armhf package and its catalog release metadata."""
import argparse
import hashlib
import json
import re
import stat
import struct
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/jinsihou19/primitive-kindle-catalog"
APPS = {
    "primitive-store": ("store", "Store.sh", "kl-store-app", "Primitive Store", "Browse and install Kindle apps"),
    "store-hello": ("store-hello", "StoreHello.sh", "store-hello", "Store Hello", "A small test app with a saved greeting counter"),
}
FIRMWARE = {"min": "5.16.2.1.1"}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def png(letter):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = []
    for y in range(96):
        row = bytearray([0])
        for x in range(96):
            border = min(x, y, 95 - x, 95 - y) in range(8, 11)
            stroke = letter == "H" and 27 <= y < 69 and (27 <= x < 33 or 63 <= x < 69 or (33 <= x < 63 and 45 <= y < 51))
            bag = letter == "S" and ((26 <= x < 70 and (42 <= y < 47 or 67 <= y < 72)) or
                                      (42 <= y < 72 and (26 <= x < 31 or 65 <= x < 70)) or
                                      (31 <= y < 43 and (38 <= x < 43 or 53 <= x < 58)) or
                                      (29 <= y < 34 and 38 <= x < 58))
            row.append(0 if border or stroke or bag else 255)
        rows.append(row)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 96, 96, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def archive(args, directory, entry, binary):
    payload = {
        f"{directory}/bin/{binary}": (args.binary.read_bytes(), 0o755),
        f"documents/{entry}": (args.entry.read_bytes(), 0o755),
    }
    manifest = dict(schema=1, id=args.app, dir=directory, version=args.version, arch="armhf",
                    firmware=FIRMWARE, requires={}, files=list(payload), hooks=[])
    destination = ROOT / "dist"
    destination.mkdir(exist_ok=True)
    top = f"{args.app}-{args.version}"
    output = destination / f"{top}-armhf.zip"
    tools_license = ROOT.parent / "primitive-launcher/tools/LICENSE-POLYFORM"
    notices = [line for line in tools_license.read_bytes().splitlines() if line.startswith(b"Required Notice:")]
    licence = args.licence.read_bytes() + b"\n" + b"\n".join(notices) + b"\n"
    files = {"manifest.json": (json_text(manifest).encode(), 0o644),
             "LICENSE": (licence, 0o644), **payload}
    with ZipFile(output, "w") as zip_file:
        for path, (data, mode) in files.items():
            member = ZipInfo(f"{top}/{path}")
            member.create_system = 3
            member.external_attr = (stat.S_IFREG | mode) << 16
            zip_file.writestr(member, data, ZIP_DEFLATED)
    raw = output.read_bytes()
    return output, dict(url=f"{REPO}/releases/download/{top}/{output.name}",
                        sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))


def catalog(args, name, subtitle, asset):
    docs = ROOT / "docs/v1"
    icon = f"icons/{args.app}.png"
    (docs / "icons").mkdir(exist_ok=True)
    (docs / icon).write_bytes(png("S" if args.app == "primitive-store" else "H"))
    listing_path = docs / "apps" / f"{args.app}.json"
    old = json.loads(listing_path.read_text())["versions"] if listing_path.exists() else []
    versions = [dict(version=args.version, date=args.date, notes=args.notes, firmware=FIRMWARE,
                     requires={}, tested_on=[], assets={"armhf": asset})]
    versions.extend(release for release in old if release["version"] != args.version)
    directory = APPS[args.app][0]
    listing = dict(schema=1, id=args.app, dir=directory, name=name, subtitle=subtitle,
                   developer={"name": "Primitive Kindle Catalog", "url": REPO}, categories=["utilities"],
                   description=subtitle, repo=REPO, licence="PolyForm-Noncommercial-1.0.0",
                   source="hosted", icon=icon, screenshots=[],
                   changes=dict(network=args.app == "primitive-store", stops_kindle_ui=False,
                                starts_at_boot=False, root_filesystem=False, hooks=False), versions=versions)
    listing_path.write_text(json_text(listing))
    index_path = docs / "index.json"
    index = json.loads(index_path.read_text())
    index["generated_at"] = args.date
    index["categories"] = [{"id": "utilities", "name": "Utilities"}]
    cards = [card for card in index["apps"] if card["id"] != args.app]
    cards.append(dict(id=args.app, dir=directory, name=name, subtitle=subtitle, categories=["utilities"],
                      icon=icon, source="hosted", latest_version=args.version, arch=["armhf"],
                      updated_at=args.date, listing=f"apps/{args.app}.json"))
    index["apps"] = sorted(cards, key=lambda card: card["id"])
    index_path.write_text(json_text(index))
    (docs / "collections.json").write_text(json_text({"schema": 1, "collections": []}))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("app", choices=APPS)
    cli.add_argument("version")
    cli.add_argument("binary", type=Path)
    cli.add_argument("entry", type=Path)
    cli.add_argument("licence", type=Path)
    cli.add_argument("--date", required=True)
    cli.add_argument("--notes", required=True)
    args = cli.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        cli.error("expected a version with three numeric components")
    elf = args.binary.open("rb").read(40)
    if elf[:6] != b"\x7fELF\x01\x01" or elf[18:20] != b"\x28\x00" or not int.from_bytes(elf[36:40], "little") & 0x400:
        cli.error("expected a little-endian ARM hard-float ELF")
    directory, entry, binary, name, subtitle = APPS[args.app]
    output, asset = archive(args, directory, entry, binary)
    catalog(args, name, subtitle, asset)
    print(output)


if __name__ == "__main__":
    main()
