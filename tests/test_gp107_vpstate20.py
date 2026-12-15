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
    ROW_BYTES,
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
        levels[0] = 0x0F  # P0
        if row_count > 3:
            levels[3] = 0x07  # P8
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


class Gp107Vpstate20DecoderTests(unittest.TestCase):
    def test_exact_gtx1050ti_rom_words_decode_to_low_14_bit_mhz(self) -> None:
        table = make_table(words={
            (0, 0): 0x02854A15,  # observed GP107: 2581 MHz
            (0, 2): 0x036C0DB0,  # observed GP107: 3504 MHz
            (3, 0): 0x02B80AE0,  # observed GP107: 2784 MHz
        })
        result = parse_vpstate20(table)
        self.assertEqual(result["boost_row"]["clocks"][0]["frequency_mhz"], 2581)
        self.assertEqual(result["boost_row"]["clocks"][2]["frequency_mhz"], 3504)
        self.assertEqual(result["rows"][3]["clocks"][0]["frequency_mhz"], 2784)

    def test_2961_mhz_is_not_rounded_down_to_2960(self) -> None:
        # The former u16-times-four interpretation returned 2960 for this word.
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
            parse_vpstate20(b"\x20\x12")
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


if __name__ == "__main__":
    unittest.main()
