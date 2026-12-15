from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.decode_gp107_vpstate20 import (
    DecodeError,
    HEADER_BYTES,
    locate_gp107_vpstate20,
    parse_vpstate20,
)

ROOT = Path(__file__).resolve().parents[1]


def make_table(
    *,
    row_count: int = 15,
    boost_row_index: int = 0,
    byte7: int = 3,
    levels: list[int] | None = None,
    words: dict[tuple[int, int], int] | None = None,
) -> bytes:
    """Build a synthetic byte table from the published 1+10x4 layout."""
    if levels is None:
        levels = [0xFF] * row_count
        levels[0] = 0x0F
        if row_count > 3:
            levels[3] = 0x07
    if words is None:
        words = {}

    header = bytes([
        0x20, HEADER_BYTES, 1, row_count, 4, 10,
        boost_row_index, byte7,
    ]) + bytes(HEADER_BYTES - 8)
    rows = bytearray()
    for row_index in range(row_count):
        row = bytearray([levels[row_index]]) + bytearray(40)
        for (word_row, slot), raw_word in words.items():
            if word_row == row_index:
                start = 1 + slot * 4
                row[start : start + 4] = raw_word.to_bytes(4, "little")
        rows.extend(row)
    return header + bytes(rows)


def make_vbios(
    *,
    bit_offset: int = 0x80,
    perf_offset: int = 0x200,
    pstate_offset: int = 0x300,
    vpstate_offset: int = 0x500,
    token_size: int = 8,
    token_version: int = 2,
    token_data_size: int = 0x3C,
    token_pointer: int | None = None,
    pstate_pointer: int | None = None,
    vpstate_pointer: int | None = None,
    checksum_valid: bool = True,
    token_count_override: int | None = None,
    extra_tokens: list[tuple[int, int, int, int]] | None = None,
    vpstate_table: bytes | None = None,
) -> bytes:
    """Build one synthetic option-ROM image with BIT -> PERF -> VPState links."""
    if token_pointer is None:
        token_pointer = perf_offset
    if pstate_pointer is None:
        pstate_pointer = pstate_offset
    if vpstate_pointer is None:
        vpstate_pointer = vpstate_offset
    tokens = list(extra_tokens or [])
    tokens.append((0x50, token_version, token_data_size, token_pointer))

    actual_vpstate = vpstate_table if vpstate_table is not None else make_table()
    bit_header_bytes = 12
    directory_end = bit_offset + bit_header_bytes + token_size * len(tokens)
    size = max(
        directory_end + 8,
        perf_offset + 0x3C,
        pstate_offset + 10 + 57,
        vpstate_offset + len(actual_vpstate),
    )
    image = bytearray(size)

    bit_header = bytearray([
        0xFF, 0xB8, ord("B"), ord("I"), ord("T"), 0,
        0x00, 0x01, bit_header_bytes, token_size, len(tokens), 0,
    ])
    bit_header[11] = (-sum(bit_header[:11])) & 0xFF if checksum_valid else 0
    image[bit_offset : bit_offset + bit_header_bytes] = bit_header

    cursor = bit_offset + bit_header_bytes
    for token_id, version, data_size, data_pointer in tokens:
        entry = bytearray(token_size)
        entry[0] = token_id
        entry[1] = version
        entry[2:4] = data_size.to_bytes(2, "little")
        pointer_width = 4 if token_size >= 8 else 2
        entry[4 : 4 + pointer_width] = data_pointer.to_bytes(pointer_width, "little")
        image[cursor : cursor + token_size] = entry
        cursor += token_size

    if token_pointer < size and token_pointer + 0x3C <= size:
        image[token_pointer : token_pointer + 0x3C] = bytes(0x3C)
        image[token_pointer : token_pointer + 4] = pstate_pointer.to_bytes(4, "little")
        image[token_pointer + 0x38 : token_pointer + 0x3C] = vpstate_pointer.to_bytes(4, "little")

    pstate_header = bytes([0x50, 10, 3, 1, 6, 9, 0, 7, 0, 0])
    image[pstate_offset : pstate_offset + 10] = pstate_header
    image[pstate_offset + 10 : pstate_offset + 10 + 57] = bytes(57)
    image[vpstate_offset : vpstate_offset + len(actual_vpstate)] = actual_vpstate

    if token_count_override is not None:
        image[bit_offset + 10] = token_count_override
        image[bit_offset + 11] = 0
        image[bit_offset + 11] = (-sum(image[bit_offset : bit_offset + 11])) & 0xFF
    return bytes(image)


class Gp107Vpstate20DecoderTests(unittest.TestCase):
    def test_exact_gtx1050ti_rom_words_decode_to_low_14_bit_mhz(self) -> None:
        table = make_table(words={
            (0, 0): 0x02854A15,
            (0, 2): 0x036C0DB0,
            (3, 0): 0x02B80AE0,
        })
        result = parse_vpstate20(table)
        self.assertEqual(result["boost_row"]["clocks"][0]["frequency_mhz"], 2581)
        self.assertEqual(result["boost_row"]["clocks"][2]["frequency_mhz"], 3504)
        self.assertEqual(result["rows"][3]["clocks"][0]["frequency_mhz"], 2784)

    def test_2961_mhz_is_not_rounded_down_to_2960(self) -> None:
        word = 2961 | (2961 << 14)
        result = parse_vpstate20(make_table(words={(0, 0): word}))
        self.assertEqual(result["boost_row"]["clocks"][0]["frequency_mhz"], 2961)

    def test_clock_slots_use_four_byte_stride(self) -> None:
        words = {(0, slot): 1000 + slot for slot in range(10)}
        result = parse_vpstate20(make_table(words=words))
        decoded = result["boost_row"]["clocks"]
        self.assertEqual([item["frequency_mhz"] for item in decoded],
                         list(range(1000, 1010)))

    def test_upper_bits_do_not_contaminate_frequency(self) -> None:
        word = (0x2AAA << 14) | 1234
        result = parse_vpstate20(make_table(words={(0, 0): word}))
        self.assertEqual(result["boost_row"]["clocks"][0]["frequency_mhz"], 1234)
        self.assertEqual(result["boost_row"]["clocks"][0]["raw_word"], f"0x{word:08x}")

    def test_zero_low_field_means_absent_even_when_upper_bits_are_set(self) -> None:
        result = parse_vpstate20(make_table(words={(0, 0): (777 << 14)}))
        clock = result["boost_row"]["clocks"][0]
        self.assertFalse(clock["present"])
        self.assertIsNone(clock["frequency_mhz"])

    def test_pstate_level_maps_to_pstate_id(self) -> None:
        result = parse_vpstate20(make_table())
        self.assertEqual(result["rows"][0]["pstate_id"], 0)
        self.assertEqual(result["rows"][3]["pstate_id"], 8)
        self.assertIsNone(result["rows"][1]["pstate_id"])

    def test_gp107_header_byte_7_is_preserved_but_not_interpreted(self) -> None:
        result = parse_vpstate20(make_table(byte7=3))
        self.assertEqual(result["header"]["byte_7_uninterpreted"], 3)
        self.assertNotIn("turbo_row", result)

    def test_table_offset_is_respected(self) -> None:
        table = make_table(words={(0, 0): 2581})
        blob = b"prefix" + table + b"suffix"
        result = parse_vpstate20(blob, offset=6)
        self.assertEqual(result["table_offset"], 6)
        self.assertEqual(result["boost_row"]["clocks"][0]["frequency_mhz"], 2581)

    def test_reserved_rows_are_retained(self) -> None:
        result = parse_vpstate20(make_table())
        self.assertTrue(result["rows"][1]["reserved"])
        self.assertEqual(result["rows"][1]["row_index"], 1)

    def test_unsupported_version_is_rejected(self) -> None:
        table = bytearray(make_table())
        table[0] = 0x10
        with self.assertRaisesRegex(DecodeError, "unsupported table version"):
            parse_vpstate20(bytes(table))

    def test_unsupported_header_or_record_geometry_is_rejected(self) -> None:
        for index, value in ((1, 0x10), (2, 2), (4, 6), (5, 4)):
            with self.subTest(index=index):
                table = bytearray(make_table())
                table[index] = value
                with self.assertRaises(DecodeError):
                    parse_vpstate20(bytes(table))

    def test_zero_rows_is_rejected(self) -> None:
        table = bytearray(make_table())
        table[3] = 0
        with self.assertRaisesRegex(DecodeError, "at least one row"):
            parse_vpstate20(bytes(table))

    def test_truncated_header_and_rows_are_rejected(self) -> None:
        with self.assertRaisesRegex(DecodeError, "truncated VPState header"):
            parse_vpstate20(bytes((32, 18)))
        with self.assertRaisesRegex(DecodeError, "truncated rows"):
            parse_vpstate20(make_table()[:-1])

    def test_boost_index_out_of_range_is_rejected(self) -> None:
        table = make_table(boost_row_index=15)
        with self.assertRaisesRegex(DecodeError, "outside row count"):
            parse_vpstate20(table)

    def test_boost_index_may_not_select_reserved_row(self) -> None:
        levels = [0xFF] * 3
        levels[0] = 0x0F
        table = make_table(row_count=3, boost_row_index=1, levels=levels)
        with self.assertRaisesRegex(DecodeError, "points to a reserved row"):
            parse_vpstate20(table)

    def test_invalid_pstate_level_is_rejected(self) -> None:
        table = make_table(levels=[0x10] + [0xFF] * 14)
        with self.assertRaisesRegex(DecodeError, "invalid P-state level"):
            parse_vpstate20(table)

    def test_negative_or_boolean_offset_is_rejected(self) -> None:
        with self.assertRaisesRegex(DecodeError, "non-negative"):
            parse_vpstate20(make_table(), -1)
        with self.assertRaisesRegex(DecodeError, "integer"):
            parse_vpstate20(make_table(), True)

    def test_bit_perf_v2_locator_resolves_exact_gp107_table(self) -> None:
        table = make_table(words={(0, 0): 2581})
        image = make_vbios(vpstate_table=table)
        location = locate_gp107_vpstate20(image)
        self.assertEqual(location["bit_directory"]["offset"], 0x80)
        self.assertEqual(location["perf_token"]["data_offset"], 0x200)
        self.assertEqual(location["pstate_table"]["offset"], 0x300)
        self.assertEqual(location["vpstate_table_offset"], 0x500)
        self.assertEqual(parse_vpstate20(image, location["vpstate_table_offset"])
                         ["boost_row"]["clocks"][0]["frequency_mhz"], 2581)

    def test_locator_respects_selected_option_rom_slice(self) -> None:
        image = make_vbios()
        prefix = b"prefix!"
        blob = prefix + image + b"trailer"
        location = locate_gp107_vpstate20(blob, len(prefix), len(image))
        self.assertEqual(location["image_range"]["offset"], len(prefix))
        self.assertEqual(location["bit_directory"]["offset"], len(prefix) + 0x80)
        self.assertEqual(location["vpstate_table_offset"], len(prefix) + 0x500)

    def test_short_bit_token_layout_uses_16_bit_data_pointer(self) -> None:
        image = make_vbios(token_size=6)
        location = locate_gp107_vpstate20(image)
        self.assertEqual(location["perf_token"]["data_offset"], 0x200)

    def test_bad_bit_checksum_is_rejected(self) -> None:
        image = make_vbios(checksum_valid=False)
        with self.assertRaisesRegex(DecodeError, "no checksum-valid BIT directory"):
            locate_gp107_vpstate20(image)

    def test_multiple_valid_bit_directories_are_rejected_as_ambiguous(self) -> None:
        image = bytearray(make_vbios())
        second_bit = 0x180
        header = bytearray(image[0x80 : 0x80 + 20])
        image[second_bit : second_bit + len(header)] = header
        with self.assertRaisesRegex(DecodeError, "found 2 checksum-valid BIT directories"):
            locate_gp107_vpstate20(bytes(image))

    def test_narrow_image_slice_disambiguates_multiple_bit_directories(self) -> None:
        image = bytearray(make_vbios())
        second_bit = 0x800
        header = bytes(image[0x80 : 0x80 + 20])
        image.extend(bytes(second_bit + len(header) - len(image)))
        image[second_bit : second_bit + len(header)] = header
        location = locate_gp107_vpstate20(bytes(image), image_offset=0, image_length=0x780)
        self.assertEqual(location["bit_directory"]["offset"], 0x80)
        self.assertEqual(location["vpstate_table_offset"], 0x500)

    def test_duplicate_perf_tokens_are_rejected(self) -> None:
        image = make_vbios(extra_tokens=[(0x50, 2, 0x3C, 0x240)])
        with self.assertRaisesRegex(DecodeError, "expected exactly one BIT 'P' token"):
            locate_gp107_vpstate20(image)

    def test_unsupported_perf_token_version_is_rejected(self) -> None:
        image = make_vbios(token_version=1)
        with self.assertRaisesRegex(DecodeError, "is not supported; expected 2"):
            locate_gp107_vpstate20(image)

    def test_short_perf_token_is_rejected(self) -> None:
        image = make_vbios(token_data_size=0x38)
        with self.assertRaisesRegex(DecodeError, "BIT 'P' token is too short"):
            locate_gp107_vpstate20(image)

    def test_perf_token_data_outside_image_is_rejected(self) -> None:
        image = make_vbios(token_pointer=0xF000)
        with self.assertRaisesRegex(DecodeError, "BIT 'P' token data range"):
            locate_gp107_vpstate20(image)

    def test_zero_pstate_pointer_is_rejected(self) -> None:
        image = make_vbios(pstate_pointer=0)
        with self.assertRaisesRegex(DecodeError, "P-state table pointer is zero"):
            locate_gp107_vpstate20(image)

    def test_zero_vpstate_pointer_is_rejected(self) -> None:
        image = make_vbios(vpstate_pointer=0)
        with self.assertRaisesRegex(DecodeError, "VPState table pointer is zero"):
            locate_gp107_vpstate20(image)

    def test_bad_pstate_table_shape_is_rejected(self) -> None:
        image = bytearray(make_vbios())
        image[0x300] = 0x10
        with self.assertRaisesRegex(DecodeError, "P-state table signature"):
            locate_gp107_vpstate20(bytes(image))

    def test_truncated_pstate_table_is_rejected(self) -> None:
        image = bytearray(make_vbios())
        image[0x300 + 3] = 0xFF
        with self.assertRaisesRegex(DecodeError, "P-state table range"):
            locate_gp107_vpstate20(bytes(image))

    def test_vpstate_pointer_to_wrong_table_is_rejected(self) -> None:
        image = make_vbios(vpstate_pointer=0x300)
        with self.assertRaisesRegex(DecodeError, "unsupported table version"):
            locate_gp107_vpstate20(image)

    def test_directory_truncation_is_rejected(self) -> None:
        image = bytearray(make_vbios())
        image[0x80 + 10] = 0xFF
        image[0x80 + 11] = 0
        image[0x80 + 11] = (-sum(image[0x80 : 0x80 + 11])) & 0xFF
        with self.assertRaisesRegex(DecodeError, "BIT token directory range"):
            locate_gp107_vpstate20(bytes(image))

    def test_cli_emits_json_for_an_offline_file(self) -> None:
        table = make_table(words={(0, 0): 2581})
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "table.bin"
            path.write_bytes(table)
            completed = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "decode_gp107_vpstate20.py"),
                 str(path), "--offset", "0"],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["boost_row"]["clocks"][0]["frequency_mhz"], 2581)
        self.assertEqual(report["evidence_scope"],
                         "offline byte-table decode only; no device or driver access")

    def test_cli_auto_locates_a_vpstate_table(self) -> None:
        image = make_vbios(vpstate_table=make_table(words={(0, 0): 2581}))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "offline-vbios.bin"
            path.write_bytes(image)
            completed = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "decode_gp107_vpstate20.py"),
                 str(path), "--locate"],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["location"]["vpstate_table_offset"], 0x500)
        self.assertEqual(report["boost_row"]["clocks"][0]["frequency_mhz"], 2581)


if __name__ == "__main__":
    unittest.main()
