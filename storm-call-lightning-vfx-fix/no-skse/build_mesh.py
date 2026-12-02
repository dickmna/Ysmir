"""Package the procedural Storm Call mesh used in the in-game comparison."""

import argparse
from hashlib import sha256
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "patches/bce-shout-models"))
from archive import Archive
from models import Nif, Shader


MESH = "meshes/magic/LightningBolt03.nif"
STOCK_HASH = "44fde71e39b534ee4513021d8d460358839d0a32594f17ba4d2b89afd4ec9779"
TESTED_HASH = "62f83abedc12daf9e2e50a0d49f00aa2bd01d612bcc31145a95fa442d8929d26"
FILENAME = "Storm Call Lightning VFX - Vanilla Arc - NIF Preview 2.zip"
IMPACT = "meshes/mps/MPSShockImpacts02.nif"
SPARK_DONOR = "meshes/mps/MPSShockImpacts01.nif"
SPARK_FILENAME = "Storm Call Lightning VFX - Arc and Impact Sparks - NIF 3.zip"
TESTED_IMPACT_HASH = "aebb579b5fdbed62098f757528b7b1c6237263b7bd39e7d7f429476b6f4ab2c9"


def scale_float(block, offset, factor):
    value, = struct.unpack_from("<f", block, offset)
    struct.pack_into("<f", block, offset, value * factor)


def build(data_dir):
    original = Archive(data_dir / "Skyrim - Meshes1.bsa").read(MESH)
    if sha256(original).hexdigest() != STOCK_HASH:
        raise ValueError("Unrecognized vanilla LightningBolt03.nif")
    nif = Nif(original)
    controller = nif.one("BSProceduralLightningController")
    parent = nif.named("NiNode", "Lightning07")
    scale_float(nif.blocks[parent], 64, 0.5)  # NiAVObject uniform scale
    # Length, Length Variation, Width, Arc Offset. Child Width Mult is a ratio.
    for offset in (68, 72, 76, 84):
        scale_float(nif.blocks[controller], offset, 2.0)

    # The third mIdle track animates ArcOffset independently of its static value.
    sequence = nif.blocks[nif.named("NiControllerSequence", "mIdle")]
    interpolator, target, _, _, _, _, _, track = struct.unpack_from("<iiB5i", sequence, 12 + 2 * 29)
    if target != controller or nif.names[track] != "ArcOffset":
        raise ValueError("Unexpected lightning animation track")
    curve_id, = struct.unpack_from("<i", nif.blocks[interpolator], 4)
    curve = nif.blocks[curve_id]
    count, interpolation = struct.unpack_from("<II", curve)
    if (count, interpolation) != (3, 2) or len(curve) != 8 + 16 * count:
        raise ValueError("Expected three quadratic ArcOffset keys")
    for key in range(count):
        # Each key stores time, value, forward tangent, backward tangent.
        for field in (4, 8, 12):
            scale_float(curve, 8 + 16 * key + field, 2.0)

    result = nif.bytes()
    if sha256(result).hexdigest() != TESTED_HASH:
        raise ValueError("Output differs from the mesh captured in game")
    return result


def build_impact(data_dir):
    archive = Archive(data_dir / "Skyrim - Meshes1.bsa")
    stock = archive.read(IMPACT)
    donor = archive.read(SPARK_DONOR)
    if sha256(stock).hexdigest() != "c99c0ad69f681695e3460820ad1fa0155a89ab1ba8fbd2b183b26d1e9928a263":
        raise ValueError("Unrecognized vanilla MPSShockImpacts02.nif")
    if sha256(donor).hexdigest() != "d9ce979848013c61e91825921be033bd8f0c06e7d4c0d2f6f8443aac49bd2bfc":
        raise ValueError("Unrecognized vanilla MPSShockImpacts01.nif")
    impact, ordinary_shock = Nif(stock), Nif(donor)

    sparks = impact.named("NiParticleSystem", "pSparks01")
    emitter = impact.blocks[39]  # pSparks01's NiPSysSphereEmitter in this stock mesh
    if struct.unpack_from("<i", emitter, 8)[0] != sparks:
        raise ValueError("Unexpected spark emitter target")
    struct.pack_into("<2f", emitter, 13, 122.0, 54.0)  # speed and variation
    struct.pack_into("<4f", emitter, 53, 5.2, 1.6, 0.63, 0.12)  # radius, lifetime and variations
    struct.pack_into("<f", emitter, 73, 20.0)  # birth sphere, originally 256
    struct.pack_into("<f", impact.blocks[32], 0, 135.0)  # particles per second
    struct.pack_into("<f", impact.blocks[34], 13, 0.27)  # emitter off key
    struct.pack_into("<4f", impact.blocks[41], 53, 0.76, 0.84, 1.0, 1.0)  # middle color

    # Use the ordinary shock sparks' 4x4 texture atlas with its native speed-to-aspect settings.
    # The prefix contains the particle capacity and rotation flags. The last byte is a PSysData flag.
    impact.blocks[28][46:-1] = ordinary_shock.blocks[7][46:-1]
    shader = Shader.read(impact.blocks[35])
    donor_shader = Shader.read(ordinary_shock.blocks[14])
    shader.source = donor_shader.source
    shader.parameters[9] = donor_shader.parameters[9]  # base color scale
    impact.blocks[35] = shader.bytes()
    result = impact.bytes()
    if sha256(result).hexdigest() != TESTED_IMPACT_HASH:
        raise ValueError("Output differs from the hit sparks captured in game")
    return result


def package(data_dir, output_dir, impact_sparks=False):
    files = {MESH: build(data_dir)}
    if impact_sparks:
        files[IMPACT] = build_impact(data_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / (SPARK_FILENAME if impact_sparks else FILENAME)
    with TemporaryDirectory(dir=output_dir) as stage:
        staged = Path(stage) / target.name
        with ZipFile(staged, "w") as archive:
            for path, content in files.items():
                entry = ZipInfo(path)
                entry.create_system = 0
                entry.external_attr = 0x20
                archive.writestr(entry, content, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(staged) as archive:
            if archive.namelist() != list(files) or any(archive.read(p) != d for p, d in files.items()):
                raise ValueError("Packaged mesh failed verification")
        staged.replace(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game_data", type=Path, help="Installed Skyrim Special Edition Data directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--impact-sparks", action="store_true", help="Include the visible on-hit spark burst")
    mode.add_argument("--write-arc", type=Path, help="Write the tested main beam NIF for another build")
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "dist")
    args = parser.parse_args()
    if args.write_arc:
        data = build(args.game_data)
        args.write_arc.parent.mkdir(parents=True, exist_ok=True)
        args.write_arc.write_bytes(data)
    else:
        print(package(args.game_data, args.output_dir, args.impact_sparks))
