"""Core reader/writer for 400 KB Apple Lisa LOS 3.0 DC42 images.

Version 0.1.1 intentionally targets the single-leaf catalog used by 400 KB
diskettes.  It can browse/extract an existing image and create a populated
image from the supplied Lisa-formatted blank template.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import struct
from typing import Callable, Iterable


HEADER_SIZE = 84
SECTOR_SIZE = 512
TAG_SIZE = 12
SECTOR_COUNT = 800
DATA_SIZE = SECTOR_COUNT * SECTOR_SIZE
TAGS_SIZE = SECTOR_COUNT * TAG_SIZE
IMAGE_SIZE = HEADER_SIZE + DATA_SIZE + TAGS_SIZE
TEXT_HEADER_SIZE = 1024
TEXT_PAGE_SIZE = 1024

FS_BLOCK0 = 28
LOGICAL_PAGE_COUNT = 772
BITMAP_PHYSICAL_SECTOR = 0x1D
SLIST_PHYSICAL_SECTORS = range(0x1E, 0x23)
CATALOG_PHYSICAL_SECTORS = range(0x23, 0x27)
MDDF_PHYSICAL_SECTORS = (0x1C, 0x12A)


class LisaDiskError(Exception):
    """A user-facing disk-image error."""


@dataclass(frozen=True)
class LisaFileInfo:
    name: str
    file_id: int
    size: int
    file_type: int
    created: int
    modified: int
    system: bool = False

    @property
    def type_name(self) -> str:
        if self.name.upper().endswith(".TEXT"):
            return "TEXT"
        if self.system:
            return "System"
        return "Binary"


@dataclass(frozen=True)
class SourceFile:
    source_path: Path
    lisa_name: str
    original_size: int
    stored_data: bytes
    is_text: bool


def _be16(value: int) -> bytes:
    return struct.pack(">H", value & 0xFFFF)


def _be32(value: int) -> bytes:
    return struct.pack(">I", value & 0xFFFFFFFF)


def _u16(buf: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from(">H", buf, offset)[0]


def _u32(buf: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from(">I", buf, offset)[0]


def _ror32(value: int) -> int:
    return ((value >> 1) | ((value & 1) << 31)) & 0xFFFFFFFF


def dc42_checksum(buf: bytes | bytearray) -> int:
    checksum = 0
    for offset in range(0, len(buf), 2):
        checksum = _ror32((checksum + _u16(buf, offset)) & 0xFFFFFFFF)
    return checksum


def windows_name(lisa_name: str) -> str:
    """Return a safe flat Windows filename for a Lisa path-like name."""
    result = lisa_name.replace("/", "-").replace("\\", "-").replace(":", "-")
    result = "".join(c if ord(c) >= 32 else "_" for c in result)
    return result.rstrip(". ") or "unnamed"


def lisa_name_from_filename(filename: str, transform: bool = True) -> str:
    """Convert a host filename to the convention used by Lisa Workshop."""
    name = filename.upper()
    if name.endswith(".UNIX.TXT"):
        name = name[: -len(".UNIX.TXT")]
    if not transform:
        return name

    dot = name.rfind(".")
    if dot > 0:
        stem, extension = name[:dot], name[dot:]
    else:
        stem, extension = name, ""
    return stem.replace(".", "/").replace("-", "/") + extension


def _validate_lisa_name(name: str) -> None:
    try:
        encoded = name.encode("mac_roman")
    except UnicodeEncodeError as exc:
        raise LisaDiskError(
            f'اسم الملف "{name}" يحتوي حروفًا لا يدعمها Lisa MacRoman.'
        ) from exc
    if not encoded or len(encoded) > 32:
        raise LisaDiskError(
            f'اسم Lisa يجب أن يكون بين 1 و32 byte: "{name}" '
            f"({len(encoded)} bytes)."
        )


def _convert_text(content: bytes) -> bytes:
    """Convert host text into Lisa Workshop's paged TEXT representation.

    Lisa text records use CR line endings and 1024-byte text pages after a
    1024-byte editor header. A logical line must never cross a text-page
    boundary; unused bytes at the end of each page are filled with NULs.
    """
    if content.endswith(b"\xFF"):
        content = content[:-1]
    content = content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")

    parts = content.split(b"\n")
    records = [line + b"\r" for line in parts[:-1]]
    if parts[-1]:
        records.append(parts[-1])

    pages: list[bytes] = []
    page = bytearray()
    for record in records:
        if len(record) > TEXT_PAGE_SIZE:
            raise LisaDiskError(
                "A line in a .TEXT file is longer than one Lisa text page "
                f"({TEXT_PAGE_SIZE - 1} characters maximum)."
            )
        if len(page) + len(record) > TEXT_PAGE_SIZE:
            pages.append(bytes(page).ljust(TEXT_PAGE_SIZE, b"\0"))
            page.clear()
        page.extend(record)

    pages.append(bytes(page).ljust(TEXT_PAGE_SIZE, b"\0"))
    return b"\0" * TEXT_HEADER_SIZE + b"".join(pages)


def _decode_text(raw: bytes) -> bytes:
    """Remove Lisa TEXT paging and expand optional leading-space compression."""
    if len(raw) < TEXT_HEADER_SIZE:
        raise LisaDiskError("The file is too short to be a Lisa TEXT file.")

    text_pages = raw[TEXT_HEADER_SIZE:]
    packed = bytearray()
    for offset in range(0, len(text_pages), TEXT_PAGE_SIZE):
        packed.extend(text_pages[offset : offset + TEXT_PAGE_SIZE].rstrip(b"\0"))

    # The Workshop Editor may encode indentation as DLE followed by
    # (0x20 + number_of_spaces). Pascal-written files can contain literal
    # spaces, so both forms are accepted.
    result = bytearray()
    at_line_start = True
    index = 0
    while index < len(packed):
        value = packed[index]
        if (
            at_line_start
            and value == 0x10
            and index + 1 < len(packed)
            and packed[index + 1] >= 0x20
        ):
            result.extend(b" " * (packed[index + 1] - 0x20))
            index += 2
            at_line_start = False
            continue
        result.append(value)
        at_line_start = value == 0x0D
        index += 1
    return bytes(result)


def _pad_binary(content: bytes) -> bytes:
    padded_size = max(SECTOR_SIZE, ((len(content) + 511) // 512) * 512)
    return content.ljust(padded_size, b"\0")


def collect_source_files(
    folder: str | os.PathLike[str],
    *,
    transform_names: bool = True,
    convert_text: bool = True,
) -> list[SourceFile]:
    root = Path(folder)
    if not root.is_dir():
        raise LisaDiskError(f"Source folder does not exist: {root}")

    paths = [
        path
        for path in sorted(p for p in root.rglob("*") if p.is_file())
        if not any(part.startswith(".") for part in path.relative_to(root).parts)
    ]
    return prepare_source_files(
        paths,
        transform_names=transform_names,
        convert_text=convert_text,
    )


def prepare_source_files(
    paths: Iterable[str | os.PathLike[str]],
    *,
    transform_names: bool = True,
    convert_text: bool = True,
) -> list[SourceFile]:
    """Prepare an explicit collection of host files for image creation."""
    unique_paths = sorted({Path(path).resolve() for path in paths})
    seen: set[str] = set()
    result: list[SourceFile] = []
    for path in unique_paths:
        if not path.is_file():
            raise LisaDiskError(f"Source file does not exist: {path}")
        lisa_name = lisa_name_from_filename(path.name, transform_names)
        _validate_lisa_name(lisa_name)
        folded = lisa_name.casefold()
        if folded in seen:
            raise LisaDiskError(
                f'Duplicate Lisa filename after conversion: "{lisa_name}".'
            )
        seen.add(folded)

        raw = path.read_bytes()
        is_text = convert_text and lisa_name.upper().endswith(".TEXT")
        stored = _convert_text(raw) if is_text else _pad_binary(raw)
        result.append(
            SourceFile(
                source_path=path,
                lisa_name=lisa_name,
                original_size=len(raw),
                stored_data=stored,
                is_text=is_text,
            )
        )

    if not result:
        raise LisaDiskError("The selected folder contains no files.")
    result.sort(key=lambda item: item.lisa_name.upper())
    return result


class LisaDiskImage:
    def __init__(self, raw: bytes, source_path: Path | None = None):
        if len(raw) != IMAGE_SIZE:
            raise LisaDiskError(
                "Version 0.1 supports only 400 KB DC42 images "
                f"({IMAGE_SIZE} bytes); this file is {len(raw)} bytes."
            )
        self.source_path = source_path
        self.header = bytearray(raw[:HEADER_SIZE])
        self.data = bytearray(raw[HEADER_SIZE : HEADER_SIZE + DATA_SIZE])
        self.tags = bytearray(raw[HEADER_SIZE + DATA_SIZE :])
        self._validate_header()

    @classmethod
    def open(cls, path: str | os.PathLike[str]) -> "LisaDiskImage":
        source = Path(path)
        try:
            raw = source.read_bytes()
        except OSError as exc:
            raise LisaDiskError(f"Could not read image: {source}") from exc
        return cls(raw, source)

    def _validate_header(self) -> None:
        data_size = _u32(self.header, 64)
        tag_size = _u32(self.header, 68)
        magic = _u16(self.header, 82)
        if data_size != DATA_SIZE or tag_size != TAGS_SIZE or magic != 0x0100:
            raise LisaDiskError(
                "The file is not a supported 400 KB DiskCopy 4.2 image."
            )
        if _u16(self.data, 14) != FS_BLOCK0:
            raise LisaDiskError("The image does not contain the expected Lisa LOS filesystem.")

    @property
    def volume_name(self) -> str:
        start = 0x1C * SECTOR_SIZE + 12
        length = self.data[start]
        raw = bytes(self.data[start + 1 : start + 1 + min(length, 32)])
        return raw.decode("mac_roman", errors="replace")

    @property
    def free_bytes(self) -> int:
        return _u32(self.data, 0x1C * SECTOR_SIZE + 186) * SECTOR_SIZE

    @property
    def checksum_status(self) -> tuple[bool, bool]:
        data_ok = dc42_checksum(self.data) == _u32(self.header, 72)
        tag_ok = dc42_checksum(self.tags[TAG_SIZE:]) == _u32(self.header, 76)
        return data_ok, tag_ok

    def _catalog_blob(self) -> bytes:
        # Version 0.1 supports the four-sector, one-leaf floppy catalog.
        return b"".join(
            self.data[s * SECTOR_SIZE : (s + 1) * SECTOR_SIZE]
            for s in CATALOG_PHYSICAL_SECTORS
        )

    def list_files(self, include_system: bool = False) -> list[LisaFileInfo]:
        catalog = self._catalog_blob()
        nkeys = _u16(catalog, len(catalog) - 12)
        if not 0 < nkeys < 64:
            raise LisaDiskError("The Lisa catalog descriptor is invalid.")
        offsets = [
            _u16(catalog, len(catalog) - 14 - index * 2)
            for index in range(nkeys)
        ]

        result: list[LisaFileInfo] = []
        for offset in offsets:
            if offset + 64 > len(catalog):
                raise LisaDiskError("A Lisa catalog record points outside the catalog.")
            entry = catalog[offset : offset + 64]
            if entry[36] != 3:
                continue
            name_raw = bytes(entry[3:36]).split(b"\0", 1)[0]
            if not name_raw:
                continue
            name = name_raw.decode("mac_roman", errors="replace")
            system = name.upper() in {
                "{!CATALOG}",
                "{!CATALOG}$R",
                "{!SAVEDESKTOP}",
                "{F7}",
            }
            if system and not include_system:
                continue
            result.append(
                LisaFileInfo(
                    name=name,
                    file_id=_u16(entry, 38),
                    size=_u32(entry, 48),
                    file_type=entry[36],
                    created=_u32(entry, 40),
                    modified=_u32(entry, 44),
                    system=system,
                )
            )
        return result

    def _slist_entry(self, file_id: int) -> tuple[int, int, int]:
        slist = b"".join(
            self.data[s * SECTOR_SIZE : (s + 1) * SECTOR_SIZE]
            for s in SLIST_PHYSICAL_SECTORS
        )
        offset = file_id * 14
        if offset + 14 > len(slist):
            raise LisaDiskError(f"File ID {file_id} is outside the S-list.")
        return (
            _u32(slist, offset),
            _u32(slist, offset + 4),
            _u32(slist, offset + 8),
        )

    def read_file(self, info: LisaFileInfo, text_mode: bool | None = None) -> bytes:
        leader_page, _, slist_size = self._slist_entry(info.file_id)
        leader_sector = FS_BLOCK0 + leader_page
        if not 0 <= leader_sector < SECTOR_COUNT:
            raise LisaDiskError(f'Invalid leader page for "{info.name}".')
        leader = self.data[
            leader_sector * SECTOR_SIZE : (leader_sector + 1) * SECTOR_SIZE
        ]

        extent_count = _u16(leader, 134)
        if extent_count > 9:
            raise LisaDiskError(f'Too many extents in "{info.name}".')
        chunks: list[bytes] = []
        for index in range(extent_count):
            offset = 136 + index * 6
            logical_page = _u32(leader, offset)
            count = _u16(leader, offset + 4)
            for page in range(logical_page, logical_page + count):
                sector = FS_BLOCK0 + page
                if not 0 <= sector < SECTOR_COUNT:
                    raise LisaDiskError(f'Invalid extent in "{info.name}".')
                chunks.append(
                    bytes(
                        self.data[
                            sector * SECTOR_SIZE : (sector + 1) * SECTOR_SIZE
                        ]
                    )
                )

        raw = b"".join(chunks)
        size = min(info.size or slist_size, len(raw))
        raw = raw[:size]
        if text_mode is None:
            text_mode = info.name.upper().endswith(".TEXT")
        if text_mode:
            try:
                raw = _decode_text(raw)
            except LisaDiskError as exc:
                raise LisaDiskError(
                    f'"{info.name}" is too short to be a Lisa TEXT file.'
                ) from exc
            raw = raw.replace(b"\r", os.linesep.encode("ascii"))
        return raw

    def extract_file(
        self,
        info: LisaFileInfo,
        destination: str | os.PathLike[str],
        *,
        text_mode: bool | None = None,
    ) -> Path:
        destination_path = Path(destination)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_path.write_bytes(self.read_file(info, text_mode))
        return destination_path

    def extract_all(
        self,
        destination_folder: str | os.PathLike[str],
        *,
        include_system: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> list[Path]:
        root = Path(destination_folder)
        root.mkdir(parents=True, exist_ok=True)
        outputs: list[Path] = []
        for info in self.list_files(include_system=include_system):
            output = root / windows_name(info.name)
            self.extract_file(info, output)
            outputs.append(output)
            if progress:
                progress(f"Extracted {info.name}")
        return outputs


def _encode_link(link: int, high_bits: int) -> int:
    encoded = 0x07FF if link < 0 else link
    if not 0 <= encoded <= 0x07FF:
        raise LisaDiskError(f"Filesystem link is outside the supported range: {link}")
    return (high_bits << 11) | encoded


def _make_tag(
    *,
    flags: int,
    file_id: int,
    relative_page: int,
    data_used: int,
    forward_link: int,
    backward_link: int,
) -> bytes:
    return b"".join(
        (
            _be16(0),
            _be16(flags),
            _be16(file_id),
            _be16(relative_page),
            _be16(_encode_link(forward_link, data_used // 32)),
            _be16(_encode_link(backward_link, data_used % 32)),
        )
    )


def _bitmap(data: bytearray) -> list[bool]:
    start = BITMAP_PHYSICAL_SECTOR * SECTOR_SIZE
    sector = data[start : start + SECTOR_SIZE]
    return [
        bool(sector[page // 8] & (1 << (page % 8)))
        for page in range(LOGICAL_PAGE_COUNT)
    ]


def _write_bitmap(data: bytearray, used: list[bool]) -> None:
    start = BITMAP_PHYSICAL_SECTOR * SECTOR_SIZE
    data[start : start + 97] = b"\0" * 97
    for page, is_used in enumerate(used):
        if is_used:
            data[start + page // 8] |= 1 << (page % 8)


def _contiguous_extents(pages: list[int]) -> list[tuple[int, int]]:
    if not pages:
        raise LisaDiskError("Cannot create a file without allocated pages.")
    result: list[tuple[int, int]] = []
    start = previous = pages[0]
    for page in pages[1:]:
        if page != previous + 1:
            result.append((start, previous - start + 1))
            start = page
        previous = page
    result.append((start, previous - start + 1))
    return result


def _make_leader(
    *,
    lisa_name: str,
    file_id: int,
    timestamp: int,
    page_count: int,
    extents: list[tuple[int, int]],
    volume_id: int,
) -> bytes:
    name = lisa_name.encode("mac_roman")
    leader = bytearray(SECTOR_SIZE)
    leader[0] = len(name)
    leader[1 : 1 + len(name)] = name
    leader[34:38] = _be32(volume_id)
    leader[38:42] = bytes((file_id - 3, 0, 0, 0))
    leader[42:44] = _be16(21)
    leader[44] = 14
    for offset in (46, 50, 54):
        leader[offset : offset + 4] = _be32(timestamp)
    leader[110:112] = _be16(1)
    leader[128:132] = _be32(page_count)
    leader[132:134] = _be16(9)
    leader[134:136] = _be16(len(extents))
    for index, (address, count) in enumerate(extents):
        offset = 136 + index * 6
        leader[offset : offset + 4] = _be32(address)
        leader[offset + 4 : offset + 6] = _be16(count)
    return bytes(leader)


def _catalog_record(
    *,
    lisa_name: str,
    file_id: int,
    timestamp: int,
    logical_size: int,
) -> bytes:
    name = lisa_name.encode("mac_roman")
    entry = bytearray(64)
    entry[0] = 36
    entry[1:3] = _be16(0)
    entry[3 : 3 + len(name)] = name
    entry[36] = 3
    entry[38:40] = _be16(file_id)
    entry[40:44] = _be32(timestamp)
    entry[44:48] = _be32(timestamp)
    entry[48:52] = _be32(logical_size)
    entry[52:56] = _be32(logical_size)
    entry[56:58] = _be16(1)
    return bytes(entry)


def _read_catalog_records(data: bytearray) -> list[bytes]:
    existing = b"".join(
        data[s * SECTOR_SIZE : (s + 1) * SECTOR_SIZE]
        for s in CATALOG_PHYSICAL_SECTORS
    )
    count = _u16(existing, len(existing) - 12)
    offsets = [
        _u16(existing, len(existing) - 14 - index * 2)
        for index in range(count)
    ]
    records: list[bytes] = []
    for index, offset in enumerate(offsets):
        next_offset = offsets[index + 1] if index + 1 < count else offset + 64
        records.append(bytes(existing[offset:next_offset]))
    return records


def _write_catalog(data: bytearray, records: list[bytes]) -> None:
    page = bytearray(b"\xFF" * 2048)
    offsets: list[int] = []
    cursor = 0
    for record in records:
        offsets.append(cursor)
        page[cursor : cursor + len(record)] = record
        cursor += len(record)
    descriptor = len(page) - 12
    table_start = descriptor - len(offsets) * 2
    if cursor > table_start:
        raise LisaDiskError(
            "The floppy catalog is full. Use fewer files or shorter filenames."
        )
    for index, offset in enumerate(offsets):
        location = len(page) - 14 - index * 2
        page[location : location + 2] = _be16(offset)
    page[descriptor : descriptor + 2] = _be16(len(records))
    page[descriptor + 2 : descriptor + 6] = _be32(0xFFFFFFFF)
    page[descriptor + 6 : descriptor + 10] = _be32(0xFFFFFFFF)
    page[descriptor + 10] = 0
    page[descriptor + 11] = 0
    for index, sector in enumerate(CATALOG_PHYSICAL_SECTORS):
        data[sector * SECTOR_SIZE : (sector + 1) * SECTOR_SIZE] = page[
            index * SECTOR_SIZE : (index + 1) * SECTOR_SIZE
        ]


def _write_slist_entry(
    data: bytearray,
    *,
    file_id: int,
    leader_page: int,
    first_data_page: int,
    logical_size: int,
) -> None:
    slist = bytearray(
        b"".join(
            data[s * SECTOR_SIZE : (s + 1) * SECTOR_SIZE]
            for s in SLIST_PHYSICAL_SECTORS
        )
    )
    offset = file_id * 14
    slist[offset : offset + 4] = _be32(leader_page)
    slist[offset + 4 : offset + 8] = _be32(first_data_page)
    slist[offset + 8 : offset + 12] = _be32(logical_size)
    slist[offset + 12 : offset + 14] = _be16(0)
    for index, sector in enumerate(SLIST_PHYSICAL_SECTORS):
        data[sector * SECTOR_SIZE : (sector + 1) * SECTOR_SIZE] = slist[
            index * SECTOR_SIZE : (index + 1) * SECTOR_SIZE
        ]


def _update_mddf(
    data: bytearray,
    *,
    empty_file: int,
    file_count: int,
    free_start: int,
    free_count: int,
) -> None:
    for sector in MDDF_PHYSICAL_SECTORS:
        offset = sector * SECTOR_SIZE
        data[offset + 158 : offset + 160] = _be16(empty_file)
        data[offset + 176 : offset + 178] = _be16(file_count)
        data[offset + 178 : offset + 182] = _be32(free_start)
        data[offset + 186 : offset + 190] = _be32(free_count)


def create_image(
    template_path: str | os.PathLike[str],
    sources: Iterable[SourceFile],
    output_path: str | os.PathLike[str],
    *,
    progress: Callable[[str], None] | None = None,
) -> Path:
    template = LisaDiskImage.open(template_path)
    source_list = list(sources)
    if not source_list:
        raise LisaDiskError("No source files were supplied.")

    data = bytearray(template.data)
    tags = bytearray(template.tags)
    header = bytearray(template.header)
    used = _bitmap(data)

    # This blank template reserves file 8/leader page 14 as its replaceable F7.
    leader_pages = [14]
    for page in range(15, LOGICAL_PAGE_COUNT):
        if len(leader_pages) == len(source_list):
            break
        if not used[page]:
            leader_pages.append(page)
    if len(leader_pages) != len(source_list):
        raise LisaDiskError("Not enough free leader pages for all selected files.")
    for page in leader_pages:
        used[page] = True

    available = [
        page for page in range(15, LOGICAL_PAGE_COUNT) if not used[page]
    ]
    needed = sum(len(source.stored_data) // SECTOR_SIZE for source in source_list)
    if len(available) < needed:
        need_kb = needed * SECTOR_SIZE // 1024
        have_kb = len(available) * SECTOR_SIZE // 1024
        raise LisaDiskError(
            f"Files do not fit on the floppy: need {need_kb} KB, "
            f"only {have_kb} KB is free."
        )

    volume_id = _u32(data, 0x1C * SECTOR_SIZE + 2)
    timestamp = _u32(data, 0x1C * SECTOR_SIZE + 88)
    new_records: list[bytes] = []
    cursor = 0
    for index, source in enumerate(source_list):
        file_id = 8 + index
        page_count = len(source.stored_data) // SECTOR_SIZE
        pages = available[cursor : cursor + page_count]
        cursor += page_count
        for page in pages:
            used[page] = True

        extents = _contiguous_extents(pages)
        if len(extents) > 9:
            raise LisaDiskError(
                f'"{source.lisa_name}" requires too many fragmented extents.'
            )
        leader = _make_leader(
            lisa_name=source.lisa_name,
            file_id=file_id,
            timestamp=timestamp,
            page_count=page_count,
            extents=extents,
            volume_id=volume_id,
        )
        leader_sector = FS_BLOCK0 + leader_pages[index]
        data[
            leader_sector * SECTOR_SIZE : (leader_sector + 1) * SECTOR_SIZE
        ] = leader
        tags[
            leader_sector * TAG_SIZE : (leader_sector + 1) * TAG_SIZE
        ] = _make_tag(
            flags=0x0100,
            file_id=(-file_id) & 0xFFFF,
            relative_page=0,
            data_used=0,
            forward_link=-1,
            backward_link=-1,
        )

        for relative_page, logical_page in enumerate(pages):
            sector = FS_BLOCK0 + logical_page
            chunk = source.stored_data[
                relative_page * SECTOR_SIZE : (relative_page + 1) * SECTOR_SIZE
            ]
            data[sector * SECTOR_SIZE : (sector + 1) * SECTOR_SIZE] = chunk
            previous = pages[relative_page - 1] if relative_page else -1
            following = pages[relative_page + 1] if relative_page + 1 < len(pages) else -1
            data_used = SECTOR_SIZE
            if not source.is_text and relative_page + 1 == len(pages):
                remainder = source.original_size % SECTOR_SIZE
                data_used = remainder or SECTOR_SIZE
            tags[sector * TAG_SIZE : (sector + 1) * TAG_SIZE] = _make_tag(
                flags=0,
                file_id=file_id,
                relative_page=relative_page,
                data_used=data_used,
                forward_link=following,
                backward_link=previous,
            )

        logical_size = len(source.stored_data) if source.is_text else source.original_size
        _write_slist_entry(
            data,
            file_id=file_id,
            leader_page=leader_pages[index],
            first_data_page=pages[0],
            logical_size=logical_size,
        )
        new_records.append(
            _catalog_record(
                lisa_name=source.lisa_name,
                file_id=file_id,
                timestamp=timestamp,
                logical_size=logical_size,
            )
        )
        if progress:
            progress(f"Added {source.lisa_name}")

    old_records = _read_catalog_records(data)
    if len(old_records) < 5:
        raise LisaDiskError("The template does not contain the expected blank catalog.")
    placeholder_name = old_records[4][3:36].split(b"\0", 1)[0]
    if placeholder_name != b"{F7}":
        raise LisaDiskError(
            "The selected image is not the supported blank template "
            "(replaceable {F7} catalog entry was not found)."
        )
    # Keep the root record and the three system records, replace {F7}.
    # This order exactly matches the first verified image used with LisaEm.
    records = [old_records[0]] + new_records + old_records[1:4]
    _write_catalog(data, records)
    _write_bitmap(data, used)
    free_pages = [page for page, is_used in enumerate(used) if not is_used]
    _update_mddf(
        data,
        empty_file=8 + len(source_list),
        file_count=7 + len(source_list),
        free_start=free_pages[0],
        free_count=len(free_pages),
    )

    header[72:76] = _be32(dc42_checksum(data))
    header[76:80] = _be32(dc42_checksum(tags[TAG_SIZE:]))
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(header + data + tags)

    # Read the result back through the public reader before reporting success.
    check = LisaDiskImage.open(output)
    visible = check.list_files()
    expected = {source.lisa_name for source in source_list}
    actual = {item.name for item in visible}
    if expected != actual:
        raise LisaDiskError("Post-build catalog verification failed.")
    if check.checksum_status != (True, True):
        raise LisaDiskError("Post-build DC42 checksum verification failed.")
    return output
