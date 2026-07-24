"""Unit and optional integration tests for the filesystem engine."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from lisa_disk_tool.core import (
    TEXT_HEADER_SIZE,
    TEXT_PAGE_SIZE,
    LisaDiskError,
    LisaDiskImage,
    _decode_text,
    create_image,
    dc42_checksum,
    lisa_name_from_filename,
    prepare_source_files,
)


class CoreUnitTests(unittest.TestCase):
    def test_lisa_filename_conversion(self) -> None:
        self.assertEqual(
            lisa_name_from_filename("Minesweeper-Main.Text"),
            "MINESWEEPER/MAIN.TEXT",
        )
        self.assertEqual(
            lisa_name_from_filename("Example.UNIX.TXT"),
            "EXAMPLE",
        )
        self.assertEqual(
            lisa_name_from_filename("keep-name.bin", transform=False),
            "KEEP-NAME.BIN",
        )

    def test_prepare_text_and_binary(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            text = root / "DEMO-MAIN.TEXT"
            binary = root / "PAYLOAD.BIN"
            text.write_bytes(b"LINE 1\r\nLINE 2")
            binary_bytes = bytes(range(256)) + b"END"
            binary.write_bytes(binary_bytes)

            sources = prepare_source_files([text, binary])
            prepared = {item.lisa_name: item for item in sources}

            lisa_text = prepared["DEMO/MAIN.TEXT"].stored_data
            self.assertTrue(prepared["DEMO/MAIN.TEXT"].is_text)
            self.assertEqual(lisa_text[:1024], b"\0" * 1024)
            self.assertTrue(lisa_text[1024:].startswith(b"LINE 1\rLINE 2"))
            self.assertEqual(len(lisa_text) % 1024, 0)

            payload = prepared["PAYLOAD.BIN"]
            self.assertFalse(payload.is_text)
            self.assertEqual(payload.stored_data[: len(binary_bytes)], binary_bytes)
            self.assertEqual(len(payload.stored_data) % 512, 0)

    def test_text_lines_never_cross_page_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            text = Path(temporary) / "PAGED.TEXT"
            host_lines = [
                b"A" * 700,
                b"B" * 400,
                b"    INDENTED LINE",
                b"END.",
            ]
            text.write_bytes(b"\r\n".join(host_lines) + b"\r\n")

            source = prepare_source_files([text])[0]
            pages = source.stored_data[TEXT_HEADER_SIZE:]
            self.assertEqual(len(pages) % TEXT_PAGE_SIZE, 0)

            page_chunks = [
                pages[offset : offset + TEXT_PAGE_SIZE]
                for offset in range(0, len(pages), TEXT_PAGE_SIZE)
            ]
            self.assertEqual(page_chunks[0].rstrip(b"\0"), host_lines[0] + b"\r")
            self.assertTrue(page_chunks[1].startswith(host_lines[1] + b"\r"))
            self.assertEqual(
                _decode_text(source.stored_data),
                b"\r".join(host_lines) + b"\r",
            )

    def test_rejects_a_line_larger_than_a_text_page(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            text = Path(temporary) / "TOO-LONG.TEXT"
            text.write_bytes(b"X" * TEXT_PAGE_SIZE + b"\r\n")
            with self.assertRaises(LisaDiskError):
                prepare_source_files([text])

    def test_decode_text_expands_workshop_indentation(self) -> None:
        raw = (
            b"\0" * TEXT_HEADER_SIZE
            + b"\x10\x24INDENTED\rEND.".ljust(TEXT_PAGE_SIZE, b"\0")
        )
        self.assertEqual(_decode_text(raw), b"    INDENTED\rEND.")

    def test_duplicate_converted_names_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "A-B.TEXT"
            second = root / "A.B.TEXT"
            first.write_text("one", encoding="ascii")
            second.write_text("two", encoding="ascii")
            with self.assertRaises(LisaDiskError):
                prepare_source_files([first, second])

    def test_dc42_checksum_is_deterministic(self) -> None:
        data = bytes(range(256)) * 4
        self.assertEqual(dc42_checksum(data), dc42_checksum(data))
        self.assertNotEqual(dc42_checksum(data), dc42_checksum(data[:-2] + b"\0\0"))

    def test_invalid_image_size_is_rejected(self) -> None:
        with self.assertRaises(LisaDiskError):
            LisaDiskImage(b"not a disk image")


@unittest.skipUnless(
    os.environ.get("LISA_BLANK_TEMPLATE"),
    "set LISA_BLANK_TEMPLATE to run local integration tests",
)
class LocalTemplateIntegrationTests(unittest.TestCase):
    def test_text_and_binary_round_trip(self) -> None:
        template = Path(os.environ["LISA_BLANK_TEMPLATE"])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            text = root / "DEMO-MAIN.TEXT"
            binary = root / "PAYLOAD.BIN"
            text_bytes = b"PROGRAM DEMO;\r\nBEGIN\r\nEND."
            binary_bytes = bytes(range(256)) * 3 + b"END"
            text.write_bytes(text_bytes)
            binary.write_bytes(binary_bytes)

            sources = prepare_source_files([text, binary])
            output = root / "test.dc42"
            create_image(template, sources, output)

            image = LisaDiskImage.open(output)
            self.assertEqual(image.checksum_status, (True, True))
            files = {item.name: item for item in image.list_files()}
            self.assertEqual(set(files), {"DEMO/MAIN.TEXT", "PAYLOAD.BIN"})
            self.assertEqual(
                image.read_file(files["DEMO/MAIN.TEXT"]).replace(b"\n", b"\r\n"),
                text_bytes,
            )
            self.assertEqual(image.read_file(files["PAYLOAD.BIN"]), binary_bytes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
