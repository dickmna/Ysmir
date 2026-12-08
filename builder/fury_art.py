"""Resolve EAE 1.2's actual hand/weapon mappings into local, dependency-free models."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "patches/bce-shout-models"))
from archive import Archive
from models import Nif, packed, string
from verify import read_records, field, effects, U32

SOURCE_HASH = "f4101b9fb9dc2d87b825c63693ea97c841cfb7efae4470748fe7001b4a1869e3"
TYPES = ("Sword", "Dagger", "WarAxe", "Mace", "Greatsword", "Battleaxe", "Warhammer", "Scimitar")
MASKS = ("Fire", "Frost", "FrostFire", "Shock", "FireShock", "FrostShock", "Chaos")


def wind_on_hand(data, node):
    # Enchant Art gets attached by the weapon controller. Hit Art needs the same
    # named-node extra data that the supplied EAE models already contain.
    nif = Nif(data)
    root = nif.blocks[0]
    count = U32(root, 4)
    at = 8 + 4 * count
    nif.names.append("AttachT")
    kind = "NiStringsExtraData"
    if kind not in nif.types:
        nif.types.append(kind)
    extra = nif.append_block(kind, packed("II", len(nif.names)-1, 1) + string("NamedNode&" + node))
    root[4:8] = packed("I", count + 1)
    root[at:at] = packed("I", extra)
    return nif.bytes()


def build(archive, game):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SOURCE_HASH:
        raise ValueError("Expected Vibrant Weapons EAE 1.2.0, Nexus file 1709413366")
    output = ROOT / "builder/obj/fury-art"
    output.mkdir(parents=True, exist_ok=True)
    files = {}

    def write(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = hashlib.sha256(data).hexdigest()

    wind = Archive(game / "Skyrim - Meshes1.bsa").read("meshes/magic/elemetalfuryenchaddon01.nif")
    for hand, node in (("R", "WEAPON"), ("L", "SHIELD")):
        write("meshes/ysmir/fury/Wind"+hand+".nif", wind_on_hand(wind, node))
    groups = [["WindR", "WindL"] * len(TYPES)]
    with TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-xf", str(archive.resolve()), "-C", tmp], check=True)
        src = Path(tmp)
        rows = {r["fid"] & 0xffffff: r for r in read_records(src / "Vibrant weapons EAE.esp")}
        meshes = Archive(src / "Vibrant weapons EAE.bsa")
        textures = Archive(src / "Vibrant weapons EAE - Textures.bsa")
        for name in textures.entries:
            write(name.replace("vibrant weapons", "ysmir/fury/arts"), textures.read(name))
        for mask in MASKS:
            rules = json.loads((src / "Enchantment Art Extender" / ("VW"+mask+".json")).read_bytes())
            choices = {key: value for item in rules["SwapData"] for key, value in item.items()}
            group = []
            for weapon in TYPES:
                choice = choices[mask+weapon]
                for hand in ("Right", "Left"):
                    ability = rows[int(choice[hand], 16)]
                    effect = rows[effects(ability)[0]["id"] & 0xffffff]
                    art = rows[U32(field(effect, "DATA"), 96) & 0xffffff]
                    if art["tag"] != "ARTO":
                        raise ValueError(art["edid"])
                    model = field(art, "MODL").rstrip(b"\0").decode().replace("\\", "/")
                    key = Path(model).stem
                    path = f"meshes/ysmir/fury/{key}.nif"
                    if path not in files:
                        raw = meshes.read("meshes/"+model)
                        # Equal-length replacement also preserves Skyrim LE-format particle blocks.
                        raw = re.sub(rb"vibrant weapons", lambda _: b"ysmir\\fury\\arts", raw, flags=re.I)
                        write(path, raw)
                    group.append(key)
            groups.append(group)
    used_textures = set()
    for name in files:
        if name.endswith(".nif"):
            mesh = (output / name).read_bytes()
            used_textures.update(s.decode().lower().replace(chr(92), "/") for s in
                                 re.findall(rb"[A-Za-z0-9_ ./\\-]+\.dds", mesh, flags=re.I))
    external = used_textures.difference(name.lower() for name in files if name.endswith(".dds"))
    for archive_path in sorted(game.glob("Skyrim - Textures*.bsa")):
        external.difference_update(Archive(archive_path).entries)
        if not external:
            break
    if external:
        raise ValueError(f"Fury models refer to missing textures: {sorted(external)}")
    (output / "groups.json").write_text(json.dumps(groups))
    (output / "files.json").write_text(json.dumps(files, indent=2))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
