"""Storage boundary, plan section 4: one append only file of
canonical entry lines. Reads stream line by line; no whole file
load is performed by this module.
"""
import json
import os

from touchstone import canonical


class Store:
    def __init__(self, path=None):
        self.path = path

    def lines(self):
        """Yield (raw_bytes_without_newline, parsed_or_None) per line,
        streaming. A final line that does not parse yields None."""
        if self.path is None or not os.path.exists(self.path):
            return
        with open(self.path, "rb") as handle:
            for raw in handle:
                line = raw.rstrip(b"\n")
                if line == b"":
                    continue
                try:
                    parsed = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    yield (line, None)
                    continue
                yield (line, parsed)

    def raw_lines(self):
        if self.path is None or not os.path.exists(self.path):
            return []
        out = []
        with open(self.path, "rb") as handle:
            for raw in handle:
                out.append(raw)
        return out

    def append(self, entry_object):
        if self.path is None:
            return
        data = canonical.encode(entry_object) + b"\n"
        with open(self.path, "ab") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())

    def truncate_to(self, byte_count):
        if self.path is None:
            return
        with open(self.path, "r+b") as handle:
            handle.truncate(byte_count)
