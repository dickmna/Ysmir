"""Compare Ysmir 1.7.1 against the immutable 1.7.0 FOMOD."""
import hashlib
import json
import os
import struct
from pathlib import Path
from zipfile import ZipFile

from verify import read_records, field, fields

ROOT = Path(__file__).resolve().parent
BASELINE = 'b9d7c13f9807da3e85293b137316e7895a30dcf0b217e62f8f4fe4f89ffce2d5'
MAIN = 'Core/Ysmir - Shout System Overhaul.esp'
USSEP = 'Optional/Ysmir - USSEP Patch.esp'

def clean_header(pex, source):
    # The compiler embeds its local path, account and machine name.
    assert pex[:4] == bytes.fromhex('fa57c0de')
    end = 16
    for _ in range(3):
        end += 2 + struct.unpack_from('>H', pex, end)[0]
    names = (source.encode(), b'Ysmir', b'Local')
    return pex[:16] + b''.join(struct.pack('>H', len(x)) + x for x in names) + pex[end:]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def shipped():
    path = Path(os.environ['YSMIR_BASELINE'])
    assert sha(path.read_bytes()) == BASELINE, 'Expected the original 1.7.0 FOMOD'
    with ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist()}


class Blob:
    def __init__(self, value):
        self.value = value

    def read_bytes(self):
        return self.value


def records(data):
    parsed = read_records(Blob(data))
    result = {r['fid']: r for r in parsed}
    assert len(result) == len(parsed)
    return result


def allowed_fields(old, new, tags):
    def rest(r):
        return dict(r, fields=[(k, v) for k, v in r['fields'] if k not in tags])
    assert rest(old) == rest(new), old['edid']


ANCIENT = 'Core/Scripts/YSMR_AncientDragonborn.pex'


def preserve_scripts():
    hashes = json.loads((ROOT / 'inputs/source-1.7.0.json').read_bytes())
    original = shipped()
    assert hashes.keys() == {n for n in original if n.endswith('.pex')}
    for name, expected in hashes.items():
        relative = Path(name).relative_to('Core')
        source = ROOT / 'package/Source' / relative.with_suffix('.psc')
        compiled = ROOT / 'package' / relative
        if name == ANCIENT:
            compiled.write_bytes(clean_header(compiled.read_bytes(), source.name))
        else:
            assert sha(source.read_text(encoding='utf-8').encode()) == expected, source
            compiled.write_bytes(original[name])


def prepare_release(files):
    return check_files(shipped(), files)


def check_files(original, files):
    assert set(files) == set(original), set(files) ^ set(original)
    changed = {n for n in original if files[n] != original[n]}
    assert changed == {MAIN, ANCIENT, 'Core/Ysmir - Readme.txt', 'fomod/info.xml'}, changed
    assert files['fomod/info.xml'] == original['fomod/info.xml'].replace(b'1.7.0', b'1.7.1')
    old, new = records(original[MAIN]), records(files[MAIN])
    assert old.keys() == new.keys()
    allowed_fields(old[0], new[0], {'SNAM'})
    assert field(new[0], 'SNAM') == field(old[0], 'SNAM').replace(b'1.7.0', b'1.7.1')
    ability = 0x4000892
    revised = {fid for fid in old if fid and old[fid] != new[fid]}
    assert revised == {ability}, [hex(i) for i in revised]
    allowed_fields(old[ability], new[ability], {'CTDA'})
    combat, aspect, player = fields(old[ability], 'CTDA')
    assert struct.unpack_from('<H', combat, 8)[0] == 289
    assert fields(new[ability], 'CTDA') == [aspect, player]
    changes = {f"{ability:08X} SPEL {new[ability]['edid']}": ['CTDA']}
    return dict(baselineVersion='1.7.0', baselineSHA256=BASELINE, pluginSHA256=sha(files[MAIN]),
                ussepSHA256=sha(files[USSEP]), ussepRecordsChanged={},
                filesIdentical=len(original)-len(changed), filesChanged=sorted(changed),
                filesAdded=[], filesRemoved=0, recordsIdentical=len(old)-1-len(revised),
                recordsChanged=changes, recordsRemoved=0, headerFields=['SNAM'], recordsAdded=[])


if __name__ == '__main__':
    preserve_scripts()
