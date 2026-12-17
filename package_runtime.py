"""Build the English installer from the verified Ysmir main mod and compatibility patches."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "package"
INSTALLER = ROOT / "installer"
DIST = ROOT / "dist"
MAIN = "Ysmir - Shout System Overhaul.esp"
PATCH = "Ysmir - Immersive Illusion Spells Patch.esp"
CHINESE_README = "Ysmir - 说明.txt"
VERSION = "1.7.0"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_main():
    report = json.loads((ROOT / "reports/verification.json").read_bytes())
    assets = json.loads((ROOT / "reports/assets.json").read_bytes())
    audio = json.loads((ROOT / "reports/shout-audio.json").read_bytes())
    pinned = json.loads((ROOT / "inputs/shout-audio-sha256.json").read_bytes())
    files = {MAIN: (PACKAGE / MAIN).read_bytes()}
    assert report["status"] == "PASS" and digest(files[MAIN]) == report["pluginSHA256"]
    assert audio["voices"]["sha256"] == pinned["voiceBsa"]
    assert {s["path"]: s["sha256"] for s in audio["samples"]} == {
        "sound/fx/ysmir/" + k: v for k, v in pinned["samples"].items()}
    assert report["shoutAudio"]["samples"] == len(audio["samples"]) and report["shoutAudio"]["releaseSlots"] == 81

    scripts = sorted((PACKAGE / "Scripts").glob("*.pex"))
    seq = sorted((PACKAGE / "SEQ").glob("*.seq"))
    assert len(seq) == 1
    for path in [*scripts, *seq]:
        files[path.relative_to(PACKAGE).as_posix()] = path.read_bytes()
    assert {key: digest(data) for key, data in files.items() if key.startswith("Scripts/")} == report["scriptSHA256"]
    for asset in [*assets, audio["voices"], *audio["samples"]]:
        name = asset["path"]
        data = (PACKAGE / name).read_bytes()
        assert name not in files and digest(data) == asset["sha256"]
        files[name] = data
    assert len(files) == len(scripts) + 3 + report["assets"] + report["shoutAudio"]["samples"]
    return files


def verified_patch():
    directory = ROOT / "patches/immersive-illusion/dist"
    report = json.loads((directory / "verification.json").read_bytes())
    source = directory / report["package"]
    assert report["status"] == "PASS" and report["patchVersion"] == "1.2.2" and report["ysmirVersion"] == VERSION
    build = json.loads((directory / "build.json").read_bytes())
    assert next(i["sha256"] for i in build["inputs"] if i["file"] == MAIN) == digest((PACKAGE / MAIN).read_bytes())
    assert digest(source.read_bytes()) == report["packageSHA256"]
    with ZipFile(source) as archive:
        assert set(archive.namelist()) == {PATCH, "README - Ysmir Illusion Patch.txt"}
        files = {n: archive.read(n) for n in archive.namelist()}
    assert digest(files[PATCH]) == report["pluginSHA256"]
    return files


def write_verified_zip(filename, files):
    target = DIST / filename
    with TemporaryDirectory(dir=DIST) as temp:
        candidate = Path(temp) / filename
        with ZipFile(candidate, "w") as archive:
            for name, data in files.items():
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(candidate) as archive:
            assert len(archive.namelist()) == len(files) and set(archive.namelist()) == set(files)
            for name, data in files.items():
                assert archive.read(name) == data
        candidate.replace(target)
    print(target)
    print("SHA256:", digest(target.read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--playtest", action="store_true", help="Also reproduce the previous flat main and playtest packages")
    args = parser.parse_args()
    DIST.mkdir(exist_ok=True)
    core, patch = verified_main(), verified_patch()
    report = json.loads((ROOT / "reports/verification.json").read_bytes())
    ussep = report["native"]["ussepPatch"]
    if not ussep:
        raise ValueError("The FOMOD requires a verified USSEP patch. Set YSMIR_USSEP_PLUGIN and rebuild.")
    ussep_data = (PACKAGE / "USSEP" / ussep["file"]).read_bytes()
    assert digest(ussep_data) == ussep["sha256"]
    files = {"Core/" + n: data for n, data in core.items()}
    files["Core/Ysmir - Readme.txt"] = (INSTALLER / "Ysmir - Readme.txt").read_bytes()
    files["Optional/" + ussep["file"]] = ussep_data
    files["Optional/" + PATCH] = patch[PATCH]
    for name in ("fomod/info.xml", "fomod/ModuleConfig.xml"):
        files[name] = (INSTALLER / name).read_bytes()
    from audit_release import prepare_release
    audit = prepare_release(files)
    filename = f"Ysmir - Shout System Overhaul v{VERSION} - FOMOD.zip"
    write_verified_zip(filename, files)
    audit["packageSHA256"] = digest((DIST / filename).read_bytes())
    (ROOT / "reports/release-diff.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")

    if args.playtest:
        flat = {**core, CHINESE_README: (PACKAGE / CHINESE_README).read_bytes()}
        write_verified_zip(f"Ysmir - Shout System Overhaul v{VERSION}.zip", flat)
        write_verified_zip(f"Ysmir {VERSION} - Playtest with Immersive Illusion patch.zip", {**flat, **patch})


if __name__ == "__main__":
    main()
