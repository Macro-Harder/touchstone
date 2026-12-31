"""Storage boundary, plan section 4: one append only file of
canonical entry lines. Reads stream line by line; no whole file
load is performed by this module.
"""
import json
import os
from typing import Any, Iterator

from touchstone import canonical


class Store:
    def __init__(self, path: Any = None) -> None:
        self.path = path

    def lines(self) -> Iterator[Any]:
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

    def stream_lines(self) -> Iterator[Any]:
        """Yield (line_without_newline, parsed_or_None, raw_length)
        per line, streaming one line at a time. Empty lines yield a
        parsed value of None with their raw length, so a caller can
        track byte offsets without holding the file in memory."""
        if self.path is None or not os.path.exists(self.path):
            return
        with open(self.path, "rb") as handle:
            for raw in handle:
                line = raw.rstrip(b"\n")
                if line == b"":
                    yield (line, None, len(raw))
                    continue
                try:
                    parsed = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    yield (line, None, len(raw))
                    continue
                yield (line, parsed, len(raw))

    def raw_lines(self) -> Iterator[Any]:
        """Yield the raw line bytes one line at a time, streaming.
        No whole file list is built by this module."""
        if self.path is None or not os.path.exists(self.path):
            return
        with open(self.path, "rb") as handle:
            for raw in handle:
                yield raw

    def append(self, entry_object: Any) -> None:
        if self.path is None:
            return
        data = canonical.encode(entry_object) + b"\n"
        with open(self.path, "ab") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())

    def truncate_to(self, byte_count: Any) -> None:
        if self.path is None:
            return
        with open(self.path, "r+b") as handle:
            handle.truncate(byte_count)
