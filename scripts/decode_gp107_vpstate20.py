#!/usr/bin/env python3
"""Decode an already-located GP107 VPState 2.0 table from an offline file.

This is deliberately not a PCI/VBIOS acquisition tool. It reads an ordinary
file supplied by the caller and a caller-supplied table offset; it never opens
a device node, accesses sysfs, loads a driver, or writes firmware.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HEADER_BYTES = 0x12
ROW_LEVEL_BYTES = 1
CLOCK_DWORD_BYTES = 4
CLOCKS_PER_ROW = 10
ROW_BYTES = ROW_LEVEL_BYTES + CLOCK_DWORD_BYTES * CLOCKS_PER_ROW
FREQUENCY_MASK = 0x3FFF
RESERVED_LEVEL = 0xFF
MAX_PSTATE_LEVEL = 0x0F


class DecodeError(ValueError):
    """The selected byte range is not a supported VPState 2.0 table."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DecodeError(message)


def _decode_clock(raw_word: int, slot: int) -> dict[str, Any]:
    # The low 14 bits are the MHz value and its presence test. The upper
    # 18 bits are retained in raw_word, but their semantics are not inferred.
    frequency_mhz = raw_word & FREQUENCY_MASK
    return {
        "slot": slot,
        "present": frequency_mhz != 0,
        "frequency_mhz": frequency_mhz if frequency_mhz != 0 else None,
        "raw_word": f"0x{raw_word:08x}",
    }


def parse_vpstate20(data: bytes, offset: int = 0) -> dict[str, Any]:
    """Parse one VPState 2.0 byte table at *offset*; no ROM scanning is done."""
    _require(isinstance(data, bytes), "input must be bytes")
    _require(isinstance(offset, int) and not isinstance(offset, bool),
             "offset must be an integer")
    _require(offset >= 0, "offset must be non-negative")
    _require(offset + HEADER_BYTES <= len(data), "truncated VPState header")

    header = data[offset : offset + HEADER_BYTES]
    version, header_len, base_entry_len, row_count = header[:4]
    clock_entry_len, clock_count, boost_row_index, byte7 = header[4:8]

    _require(version == 0x20, f"unsupported table version 0x{version:02x}; expected 0x20")
    _require(header_len == HEADER_BYTES,
             f"unsupported header length 0x{header_len:02x}; expected 0x12")
    _require(base_entry_len == ROW_LEVEL_BYTES,
             f"unsupported base-entry length {base_entry_len}; expected 1")
    _require(clock_entry_len == CLOCK_DWORD_BYTES,
             f"unsupported clock-entry length {clock_entry_len}; expected 4")
    _require(clock_count == CLOCKS_PER_ROW,
             f"unsupported clock count {clock_count}; expected 10")
    _require(row_count > 0, "table must contain at least one row")

    table_bytes = HEADER_BYTES + row_count * ROW_BYTES
    end = offset + table_bytes
    _require(end <= len(data),
             f"truncated rows: need {table_bytes} bytes at offset 0x{offset:x}, "
             f"have {len(data) - offset}")

    rows: list[dict[str, Any]] = []
    for row_index in range(row_count):
        row_start = offset + HEADER_BYTES + row_index * ROW_BYTES
        level = data[row_start]
        _require(
            level == RESERVED_LEVEL or level <= MAX_PSTATE_LEVEL,
            f"row {row_index}: invalid P-state level 0x{level:02x}",
        )
        clocks: list[dict[str, Any]] = []
        for slot in range(CLOCKS_PER_ROW):
            word_start = row_start + ROW_LEVEL_BYTES + slot * CLOCK_DWORD_BYTES
            raw_word = int.from_bytes(data[word_start : word_start + CLOCK_DWORD_BYTES],
                                      byteorder="little", signed=False)
            clocks.append(_decode_clock(raw_word, slot))

        rows.append({
            "row_index": row_index,
            "reserved": level == RESERVED_LEVEL,
            "pstate_level": None if level == RESERVED_LEVEL else level,
            "pstate_id": None if level == RESERVED_LEVEL else MAX_PSTATE_LEVEL - level,
            "clocks": clocks,
        })

    _require(boost_row_index < row_count,
             f"boost row index {boost_row_index} is outside row count {row_count}")
    boost_row = rows[boost_row_index]
    _require(not boost_row["reserved"],
             f"boost row index {boost_row_index} points to a reserved row")

    return {
        "format": "VPState 2.0",
        "table_offset": offset,
        "table_bytes": table_bytes,
        "header": {
            "version": version,
            "header_bytes": header_len,
            "base_entry_bytes": base_entry_len,
            "row_count": row_count,
            "clock_entry_bytes": clock_entry_len,
            "clock_count": clock_count,
            "boost_row_index": boost_row_index,
            # The observed GP107 header's byte 7 is deliberately opaque here.
            # Do not infer GP102 factory-turbo semantics from this byte.
            "byte_7_uninterpreted": byte7,
            "remaining_bytes_hex": header[8:].hex(),
        },
        "boost_row": boost_row,
        "rows": rows,
        "evidence_scope": "offline byte-table decode only; no device or driver access",
    }


def _parse_int(value: str) -> int:
    try:
        return int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid integer: {value}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path,
                        help="ordinary file containing an already-located VPState 2.0 table")
    parser.add_argument("--offset", type=_parse_int, default=0,
                        help="byte offset of the table in the file (decimal or 0x-prefixed)")
    args = parser.parse_args(argv)

    try:
        content = args.image.read_bytes()
        report = parse_vpstate20(content, args.offset)
    except OSError as exc:
        print(f"VPSTATE20-READ-ERROR: {exc}", file=sys.stderr)
        return 2
    except DecodeError as exc:
        print(f"VPSTATE20-DECODE-ERROR: {exc}", file=sys.stderr)
        return 1

    report["input_name"] = args.image.name
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
