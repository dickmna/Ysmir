"""Elemental Fury's native two moving particle strips, mapped to local V.A.E.R. artwork."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "patches/bce-shout-models"))
from archive import Archive
from models import Nif, Shader, packed, string, unpack

VAER = "a008cb1a00dcfbc5a1d8db2b9ba57ba68111492143deaac0bf5050fdb4afdb43"
# Source atlases are BC7. Each contains four horizontal strips.
ATLASES = {"Fire":"FireFx.dds", "Frost":"IceFx.dds", "Shock":"ShockFX.dds", "Chaos":"ChaosFx.dds"}
# First element of a pair colours the opening gust as in 1.4.29.
PAIRS = {"FrostFire":("Frost","Fire"), "FrostShock":("Shock","Frost"), "FireShock":("Shock","Fire")}
# Peak colour and intensity. The mixed textures carry their own two hues.
LIGHT = {
    "Fire":       ((1.00, .82, .58), 2.45),
    "Frost":      ((.40, .90, 1.00), 2.40),
    "Shock":      ((.92, .85, 1.00), 3.40),
    "Chaos":      ((1.00,.94, 1.00), 2.55),
    "FrostFire":  ((.90, .95, 1.00), 2.425),
    "FrostShock": ((.80, .90, 1.00), 2.90),
    "FireShock":  ((1.00,.88, 1.00), 2.925),
}


def paired_atlas(first, second):
    """Retain the first two strips of one texture and the last two of the other."""
    if (first[:148] != second[:148] or unpack("I",first,128) != (98,) or
            unpack("I",first,28) != (11,) or len(first) != len(second)):
        raise ValueError("Mismatched V.A.E.R. BC7 mip chains")
    # Use whole 4x4 blocks, without re-encoding. Below 8x8 the whole mip
    # fits in one block, so keep its original distant fallback.
    result = bytearray(first)
    offset = 148
    for level in range(11):
        size = 16 * max(1, 256 >> level) ** 2
        if size > 16:
            bottom = slice(offset + size // 2, offset + size)
            result[bottom] = second[bottom]
        offset += size
    if offset != len(result):
        raise ValueError("Unexpected BC7 file size")
    return bytes(result)


def attach(nif, node):
    """The vanilla enchantment gets a node from the engine. A hit-art model needs its own."""
    root = nif.blocks[0]
    count, = unpack("I", root, 4)
    at = 8 + 4 * count
    nif.names.append("AttachT")
    kind = "NiStringsExtraData"
    if kind not in nif.types:
        nif.types.append(kind)
    extra = nif.append_block(kind, packed("II", len(nif.names)-1, 1) + string("NamedNode&" + node))
    root[4:8] = packed("I", count + 1)
    root[at:at] = packed("I", extra)


def colour_wind(nif, label):
    # Keep Skyrim's controller keys, emitter geometry and physics byte-for-byte.
    # The outer burst ends after 50 frames. Only the inner spiral loops.
    if (nif.indices("BSPSysSimpleColorModifier"), nif.indices("BSEffectShaderProperty")) != ([82,102], [76,96]):
        raise ValueError("Unsupported Elemental Fury wind mesh")
    gust = PAIRS[label][0] if label in PAIRS else label
    for layer, shader_id, color_id, alpha in ((gust,76,82,.61), (label,96,102,.54)):
        rgb, intensity = LIGHT[layer]
        material = Shader.read(nif.blocks[shader_id])
        material.source = "textures\\ysmir\\fury\\" + layer + ".dds"
        material.parameters[9] = intensity
        nif.blocks[shader_id] = bytearray(material.bytes())
        colors = nif.blocks[color_id]
        assert len(colors) == 85 and unpack("I",colors,8) == (shader_id - 1,)
        struct.pack_into("<4f",colors,53,*rgb,alpha)


def build(archive, game):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != VAER:
        raise ValueError("Expected VAEReborn FOMOD Version 2B (145018)")
    output = ROOT / "builder/obj/fury-art"
    files = {}

    def write(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = hashlib.sha256(data).hexdigest()

    atlases = {}
    for name, atlas in ATLASES.items():
        member = "L3sVAEReborn/10 Game Version/AE/textures/effects/" + atlas
        dds = subprocess.check_output(["tar", "-xOf", str(archive.resolve()), member])
        if dds[:4] != b"DDS " or unpack("II",dds,12) != (1024,1024):
            raise ValueError(member)
        atlases[name] = dds
    for name, (first, second) in PAIRS.items():
        atlases[name] = paired_atlas(atlases[first], atlases[second])
    for name, dds in atlases.items():
        write(f"textures/ysmir/fury/{name}.dds", dds)
    wind = Archive(game / "Skyrim - Meshes1.bsa").read("meshes/magic/elemetalfuryenchaddon01.nif")
    for label in ("Wind", *atlases):
        for hand, node in (("R","WEAPON"), ("L","SHIELD")):
            nif = Nif(wind)
            if label != "Wind":
                colour_wind(nif, label)
            attach(nif, node)
            result = nif.bytes()
            if Nif(result).bytes() != result:
                raise ValueError(f"Round trip failed for {label}{hand}")
            write(f"meshes/ysmir/fury/{label}{hand}.nif", result)
    (output / "files.json").write_text(json.dumps(files, indent=2))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
