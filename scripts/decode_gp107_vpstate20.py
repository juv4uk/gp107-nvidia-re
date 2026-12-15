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



BIT_SIGNATURE = bytes((255, 184, 66, 73, 84, 0))
BIT_MIN_HEADER_BYTES = 12
BIT_MIN_TOKEN_BYTES = 6
PERF_TOKEN_ID = 0x50
PERF_TOKEN_VERSION = 2
PERF_TOKEN_BYTES_FOR_VPSTATE = 0x3C
PERF_PSTATE_POINTER_OFFSET = 0x00
PERF_VPSTATE_POINTER_OFFSET = 0x38
PSTATE_HEADER_BYTES = 10
PSTATE_RECORD_BYTES = 3 + 9 * 6


def _bounded_slice(data: bytes, offset: int, size: int, label: str) -> bytes:
    _require(isinstance(offset, int) and not isinstance(offset, bool),
             f"{label} offset must be an integer")
    _require(isinstance(size, int) and not isinstance(size, bool),
             f"{label} size must be an integer")
    _require(offset >= 0 and size >= 0, f"{label} range must be non-negative")
    end = offset + size
    _require(end <= len(data), f"{label} range 0x{offset:x}..0x{end:x} exceeds image")
    return data[offset:end]


def _parse_bit_directory(image: bytes, bit_offset: int) -> dict[str, Any]:
    """Validate one BIT directory in a caller-selected, single-image byte slice."""
    fixed = _bounded_slice(image, bit_offset, BIT_MIN_HEADER_BYTES, "BIT header")
    _require(fixed[:6] == BIT_SIGNATURE, "BIT signature mismatch")
    header_size = fixed[8]
    token_size = fixed[9]
    token_count = fixed[10]
    _require(header_size >= BIT_MIN_HEADER_BYTES,
             f"BIT header size {header_size} is smaller than 12")
    header = _bounded_slice(image, bit_offset, header_size, "BIT header")
    _require(sum(header) & 0xFF == 0, "BIT header checksum is not zero")
    _require(token_size >= BIT_MIN_TOKEN_BYTES,
             f"BIT token entry size {token_size} is smaller than 6")
    directory_offset = bit_offset + header_size
    directory_bytes = token_size * token_count
    directory = _bounded_slice(image, directory_offset, directory_bytes, "BIT token directory")

    tokens: list[dict[str, int]] = []
    for index in range(token_count):
        start = index * token_size
        entry = directory[start : start + token_size]
        data_pointer = (
            int.from_bytes(entry[4:8], "little")
            if token_size >= 8
            else int.from_bytes(entry[4:6], "little")
        )
        tokens.append({
            "index": index,
            "id": entry[0],
            "version": entry[1],
            "data_size": int.from_bytes(entry[2:4], "little"),
            "data_pointer": data_pointer,
        })

    return {
        "offset": bit_offset,
        "bcd_version": int.from_bytes(fixed[6:8], "little"),
        "header_size": header_size,
        "token_entry_size": token_size,
        "token_count": token_count,
        "directory_offset": directory_offset,
        "directory_bytes": directory_bytes,
        "tokens": tokens,
    }


def _validate_pstate_table(image: bytes, table_offset: int) -> dict[str, int]:
    header = _bounded_slice(image, table_offset, PSTATE_HEADER_BYTES, "P-state table header")
    _require(header[0] == 0x50, "P-state table signature is not 0x50")
    _require(header[1] == PSTATE_HEADER_BYTES,
             f"unsupported P-state header size {header[1]}")
    _require(header[2] == 3, f"unsupported P-state base record size {header[2]}")
    row_count = header[3]
    _require(row_count > 0, "P-state table has no rows")
    _require(header[4] == 6, f"unsupported P-state clock field size {header[4]}")
    _require(header[5] == 9, f"unsupported P-state clock-domain count {header[5]}")
    total_bytes = PSTATE_HEADER_BYTES + row_count * PSTATE_RECORD_BYTES
    _bounded_slice(image, table_offset, total_bytes, "P-state table")
    return {
        "offset": table_offset,
        "header_bytes": PSTATE_HEADER_BYTES,
        "row_count": row_count,
        "record_bytes": PSTATE_RECORD_BYTES,
        "table_bytes": total_bytes,
    }


def locate_gp107_vpstate20(
    data: bytes,
    image_offset: int = 0,
    image_length: int | None = None,
) -> dict[str, Any]:
    """Resolve BIT -> unique PERF v2 token -> P-state and VPState 2.0 tables.

    All VBIOS-relative pointers are interpreted relative to the selected image
    slice. If a file contains several option-ROM images, pass the exact slice
    with image_offset/image_length; ambiguous BIT directories are rejected.
    """
    _require(isinstance(data, bytes), "input must be bytes")
    _require(isinstance(image_offset, int) and not isinstance(image_offset, bool),
             "image_offset must be an integer")
    _require(image_offset >= 0, "image_offset must be non-negative")
    if image_length is None:
        image_length = len(data) - image_offset
    _require(isinstance(image_length, int) and not isinstance(image_length, bool),
             "image_length must be an integer")
    _require(image_length > 0, "image_length must be positive")
    selected_image = _bounded_slice(data, image_offset, image_length, "selected image")

    signatures: list[int] = []
    valid_directories: list[dict[str, Any]] = []
    errors: list[str] = []
    search_end = max(0, len(selected_image) - len(BIT_SIGNATURE) + 1)
    for candidate in range(search_end):
        if selected_image[candidate : candidate + len(BIT_SIGNATURE)] != BIT_SIGNATURE:
            continue
        signatures.append(candidate)
        try:
            valid_directories.append(_parse_bit_directory(selected_image, candidate))
        except DecodeError as exc:
            errors.append(f"0x{candidate:x}: {exc}")

    _require(
        len(valid_directories) > 0,
        "no checksum-valid BIT directory found"
        + (f" (signature candidates: {len(signatures)}; {errors[0]})" if errors else ""),
    )
    _require(
        len(valid_directories) == 1,
        f"found {len(valid_directories)} checksum-valid BIT directories; "
        "select a narrower single-image range",
    )
    bit = valid_directories[0]
    perf_tokens = [token for token in bit["tokens"] if token["id"] == PERF_TOKEN_ID]
    _require(len(perf_tokens) == 1,
             f"expected exactly one BIT 'P' token, found {len(perf_tokens)}")
    perf = perf_tokens[0]
    _require(perf["version"] == PERF_TOKEN_VERSION,
             f"BIT 'P' token version {perf['version']} is not supported; expected 2")
    _require(perf["data_size"] >= PERF_TOKEN_BYTES_FOR_VPSTATE,
             f"BIT 'P' token is too short: {perf['data_size']} bytes; "
             f"need at least 0x{PERF_TOKEN_BYTES_FOR_VPSTATE:x}")

    perf_data = _bounded_slice(
        selected_image, perf["data_pointer"], perf["data_size"], "BIT 'P' token data"
    )
    pstate_pointer = int.from_bytes(
        perf_data[PERF_PSTATE_POINTER_OFFSET : PERF_PSTATE_POINTER_OFFSET + 4], "little"
    )
    vpstate_pointer = int.from_bytes(
        perf_data[PERF_VPSTATE_POINTER_OFFSET : PERF_VPSTATE_POINTER_OFFSET + 4], "little"
    )
    _require(pstate_pointer != 0, "BIT 'P' P-state table pointer is zero")
    _require(vpstate_pointer != 0, "BIT 'P' VPState table pointer is zero")

    pstate = _validate_pstate_table(selected_image, pstate_pointer)
    vpstate_global_offset = image_offset + vpstate_pointer
    vpstate = parse_vpstate20(data, vpstate_global_offset)

    return {
        "image_range": {"offset": image_offset, "bytes": image_length},
        "bit_directory": {
            "offset": image_offset + bit["offset"],
            "bcd_version": bit["bcd_version"],
            "header_bytes": bit["header_size"],
            "token_entry_bytes": bit["token_entry_size"],
            "token_count": bit["token_count"],
        },
        "perf_token": {
            "directory_index": perf["index"],
            "version": perf["version"],
            "data_bytes": perf["data_size"],
            "data_offset": image_offset + perf["data_pointer"],
        },
        "pstate_table": {
            **pstate,
            "offset": image_offset + pstate["offset"],
        },
        "vpstate_table_offset": vpstate_global_offset,
        "vpstate_table_bytes": vpstate["table_bytes"],
        "evidence_scope": "offline single-image directory and table resolution; no device or driver access",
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
                        help="byte offset of an already-located table (decimal or 0x-prefixed)")
    parser.add_argument("--locate", action="store_true",
                        help="resolve one checksum-valid BIT directory and its unique PERF v2 VPState 2.0 table")
    parser.add_argument("--image-offset", type=_parse_int, default=0,
                        help="start of one option-ROM image within the file; used with --locate")
    parser.add_argument("--image-length", type=_parse_int, default=None,
                        help="length of that option-ROM image; defaults to the remainder of the file")
    args = parser.parse_args(argv)

    try:
        content = args.image.read_bytes()
        if args.locate:
            location = locate_gp107_vpstate20(content, args.image_offset, args.image_length)
            report = parse_vpstate20(content, location["vpstate_table_offset"])
            report["location"] = location
            report["evidence_scope"] = (
                "offline selected-image BIT/PERF/VPState resolution only; no device or driver access"
            )
        else:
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
