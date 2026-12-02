"""Read named entries from the SSE BSA archives used by this patch."""
from pathlib import Path
import struct

import lz4.frame


class Archive:
    def __init__(self, path):
        self.path = Path(path)
        with self.path.open("rb") as src:
            magic, version, start, self.flags, folders, files, _, names_size, _ = struct.unpack(
                "<4s8I", src.read(36))
            if magic != b"BSA\0" or version != 105 or self.flags & 3 != 3:
                raise ValueError(f"Expected an SSE archive with file names: {path}")
            src.seek(start)
            counts = [n for _, n, _, _ in struct.iter_unpack("<QIIQ", src.read(24 * folders))]
            records = []
            for count in counts:
                directory = src.read(src.read(1)[0]).rstrip(b"\0").decode("utf-8", "surrogateescape")
                records.extend((directory, size, pos) for _, size, pos in
                               struct.iter_unpack("<QII", src.read(count * 16)))
            names = src.read(names_size).split(b"\0")
        if len(records) != files or len(names) != files + 1:
            raise ValueError(f"Invalid BSA index: {path}")
        self.entries = {
            (directory + "/" + name.decode("utf-8", "surrogateescape")).replace("\\", "/").lower():
            (size, pos) for (directory, size, pos), name in zip(records, names)
        }

    def read(self, name):
        size, pos = self.entries[name.replace("\\", "/").lower()]
        with self.path.open("rb") as src:
            src.seek(pos)
            raw = src.read(size & 0x3fffffff)
        if self.flags & 0x100:
            raw = raw[1 + raw[0]:]
        if bool(self.flags & 4) ^ bool(size & 0x40000000):
            expected, = struct.unpack_from("<I", raw)
            raw = lz4.frame.decompress(raw[4:])
            if len(raw) != expected:
                raise ValueError(f"Truncated entry: {name}")
        return raw
