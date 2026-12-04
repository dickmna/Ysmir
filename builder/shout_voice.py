"""Rebuild player shout dialogue from official takes, preserving their pitch and lip data."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'patches/bce-shout-models'))
from archive import Archive

# These are the original four dialogue phases. A held first word is followed by
# a separate release line. Match the existing echo on two- and three-word releases.
RELEASE = {'voicepowers_shout02', 'voicepowers_shout03', 'dlc2init_shout2', 'dlc2init_shout3'}
DRY = {'voicepowers_shout01a', 'voicepowers_shout01b', 'dlc2init_shout1a', 'dlc2init_shout1b'}


def echo_voice(raw, encoder, work):
    magic, version, lip_size = struct.unpack_from('<4sII', raw)
    start = 12 + lip_size
    assert (magic, version, raw[start:start+4]) == (b'FUZE', 1, b'RIFF')
    original, decoded, mixed, encoded = [work / n for n in ('original.xwm', 'decoded.wav', 'mixed.wav', 'echo.xwm')]
    original.write_bytes(raw[start:])
    subprocess.run([encoder, original, decoded], capture_output=True, check=True)
    with wave.open(str(decoded)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 44100)
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float64)
    delay = round(0.30 * 44100)
    # Mix only time-delayed copies of the same performance at its original rate.
    out = np.zeros(len(pcm) + 5 * delay)
    out[:len(pcm)] = pcm
    for tap in range(1, 6):
        offset = tap * delay
        out[offset:offset+len(pcm)] += (0.30 * 0.25**(tap-1)) * pcm
    audible = np.flatnonzero(np.abs(out) >= 8)
    if not len(audible):
        return raw
    out = out[:max(len(pcm), int(audible[-1])+1+882)]
    gain = min(1.0, 30000 / np.max(np.abs(out)))
    with wave.open(str(mixed), 'wb') as w:
        w.setparams((1, 2, 44100, 0, 'NONE', 'not compressed'))
        w.writeframes(np.rint(gain*out).astype('<i2').tobytes())
    subprocess.run([encoder, '-b', '48000', mixed, encoded], capture_output=True, check=True)
    audio = encoded.read_bytes()
    assert audio[:4] == b'RIFF' and audio[8:12] == b'XWMA'
    return raw[:start] + audio


def build(game, template, encoder, output, report):
    original = Archive(game / 'Skyrim - Voices_en0.bsa')
    # Only the released response paths and BSA directory layout are reused.
    # Every byte of original voice audio comes from the official voice archive.
    directory = bytearray(template.read_bytes())
    # Both archives have the same directory layout. Original performances always come from Skyrim.
    pinned = json.loads((Path(__file__).resolve().parent.parent / 'inputs/shout-audio-sha256.json').read_bytes())
    assert sha256(directory).hexdigest() in {
        'fd12dee7b07aaece79f830e27711ddbc18a2592304bc79ba76d0201739813f73', pinned['voiceBsa']}
    magic, version, start, flags, folders, files, _, name_size, kind = struct.unpack_from('<4s8I', directory)
    assert (magic, version, flags, files, kind) == (b'BSA\0', 105, 0x13, 1166, 8)
    pos = start + 24 * folders
    rows = []
    for i in range(folders):
        size = directory[pos]
        folder = directory[pos+1:pos+size].decode().lower().replace('\\', '/')
        pos += size + 1
        count, = struct.unpack_from('<I', directory, start+24*i+8)
        for _ in range(count):
            rows.append((folder, pos+8))
            pos += 16
    names = directory[pos:pos+name_size].rstrip(b'\0').split(b'\0')
    assert len(rows) == len(names) == files
    del directory[pos+name_size:]
    items = [(folder+'/'+name.decode().lower(), index) for (folder,index),name in zip(rows,names)]
    phases = Counter()
    for name, _ in items:
        phase = Path(name).name.rsplit('_',2)[0]
        assert phase in RELEASE | DRY and name in original.entries, name
        phases[phase] += 1
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        scratch = Path(tmp)
        def render(item):
            name, _ = item
            raw = original.read(name)
            if Path(name).name.rsplit('_',2)[0] not in RELEASE:
                return raw
            with TemporaryDirectory(dir=scratch) as tmp_line:
                return echo_voice(raw, encoder, Path(tmp_line))
        with ThreadPoolExecutor(max_workers=6) as pool:
            for (name, index), raw in zip(items, pool.map(render, items)):
                struct.pack_into('<II', directory, index, len(raw), len(directory))
                directory.extend(raw)
        candidate = scratch/output.name
        candidate.write_bytes(directory)
        archive = Archive(candidate)
        assert set(archive.entries) == {name for name,_ in items}
        for name,_ in items:
            packed, take = archive.read(name), original.read(name)
            start = 12 + struct.unpack_from('<I', take, 8)[0]
            assert packed[:start] == take[:start]
            if Path(name).name.rsplit('_',2)[0] in DRY:
                assert packed == take
        candidate.replace(output)
    summary = dict(count=files, dry=sum(phases[n] for n in DRY), echo=sum(phases[n] for n in RELEASE),
                   sampleRate=44100, delaySeconds=0.30, pitchRatio=1, archiveSHA256=sha256(directory).hexdigest())
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(summary,indent=2)+'\n', encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('game','template','encoder','output','report'):
        p.add_argument('--'+key,required=True,type=Path)
    build(**vars(p.parse_args()))
