"""Compare Ysmir 1.7.0 against the immutable 1.6.2 FOMOD."""
import hashlib
import json
import os
import struct
from pathlib import Path
from zipfile import ZipFile

from verify import read_records, field, fields

ROOT = Path(__file__).resolve().parent
BASELINE = 'f453e1f15988655340d9306bbcadabc14ed09d64c0247f75f6baea061698ae47'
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
    assert sha(path.read_bytes()) == BASELINE, 'Expected the original 1.6.2 FOMOD'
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


OVERRIDES = ('DLC2VoiceFireBreathScript', 'FreeformHighHrothgarBScript')


def preserve_scripts():
    # 1.6.2 shipped the 12 unchanged scripts from 1.5.4.
    hashes = json.loads((ROOT / 'inputs/source-1.5.4.json').read_bytes())
    original = shipped()
    assert hashes.keys() == {n for n in original if n.endswith('.pex')}
    for name, expected in hashes.items():
        relative = Path(name).relative_to('Core')
        source = ROOT / 'package/Source' / relative.with_suffix('.psc')
        compiled = ROOT / 'package' / relative
        assert sha(source.read_text(encoding='utf-8').encode()) == expected, source
        compiled.write_bytes(original[name])
    for name in OVERRIDES:
        compiled = ROOT / 'package/Scripts' / (name + '.pex')
        compiled.write_bytes(clean_header(compiled.read_bytes(), name + '.psc'))


def prepare_release(files):
    return check_files(shipped(), files)


def check_files(original, files):
    extra = {f'Core/Scripts/{name}.pex' for name in OVERRIDES}
    assert set(files) == set(original) | extra, set(files) ^ (set(original) | extra)
    changed = {n for n in original if files[n] != original[n]}
    assert changed == {MAIN, 'Core/Ysmir - Readme.txt', 'fomod/info.xml'}, changed
    assert files['fomod/info.xml'] == original['fomod/info.xml'].replace(b'1.6.2', b'1.7.0')
    old, new = records(original[MAIN]), records(files[MAIN])
    allowed_fields(old[0], new[0], {'HEDR', 'SNAM'})
    assert field(new[0], 'SNAM') == field(old[0], 'SNAM').replace(b'1.6.2', b'1.7.0')
    added = set(new) - set(old)
    assert added == {0x301f990, *range(0x40009ee, 0x40009f2)} and old.keys() <= new.keys(), added
    whitelist = {
        **{i:{'SPIT'} for i in (0x51967,0x51964,0x51969,0x20030d5)},
        **{i:{'DATA'} for i in (0x562ea,0x562eb,0x5d171)},
        0x64d68:{'VMAD'}, 0x5a6f6:{'CTDA'},
        **{i:{'KSIZ','KWDA','DATA','SNDD'} for i in (0x30200bd,0x3028ebb,0x30200bf)},
        **{i:{'KSIZ','KWDA'} for i in (0x303cecd,0x40008bf,0x40008c0,0x40008c1)},
        0x301df9b:{'PRKE','DATA','PRKC','CTDA','EPFT','EPFD','PRKF'},
        0x4000890:{'SPIT','EFID','EFIT','CTDA'}
    }
    revised = {fid for fid in old if fid and old[fid] != new[fid]}
    assert revised == whitelist.keys(), [(hex(i), new[i]['edid']) for i in revised ^ whitelist.keys()]
    changes = {}
    for fid in sorted(revised):
        allowed_fields(old[fid],new[fid],whitelist[fid])
        changes[f"{fid:08X} {new[fid]['tag']} {new[fid]['edid']}"] = sorted(
            t for t in whitelist[fid] if fields(old[fid], t) != fields(new[fid], t))
    assert new[0x301df9b]['fields'][:len(old[0x301df9b]['fields'])] == old[0x301df9b]['fields']
    return dict(baselineVersion='1.6.2', baselineSHA256=BASELINE, pluginSHA256=sha(files[MAIN]),
                ussepSHA256=sha(files[USSEP]), ussepRecordsChanged={},
                filesIdentical=len(original)-len(changed), filesChanged=sorted(changed),
                filesAdded=sorted(extra), filesRemoved=0, recordsIdentical=len(old)-1-len(revised),
                recordsChanged=changes, recordsRemoved=0, headerFields=['HEDR','SNAM'],
                recordsAdded=[f"{fid:08X} {new[fid]['edid']}" for fid in sorted(added)])


if __name__ == '__main__':
    preserve_scripts()
