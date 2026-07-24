"""Command-line interface for Lisa Disk Image Tool."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .core import (
    LisaDiskError,
    LisaDiskImage,
    collect_source_files,
    create_image,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create, list, and extract Lisa LOS 3.0 400 KB DC42 images."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Create an image from a folder")
    create.add_argument("source", type=Path, help="Folder containing host files")
    create.add_argument("output", type=Path, help="Output .dc42 path")
    create.add_argument(
        "--template",
        type=Path,
        required=True,
        help="User-supplied blank Lisa LOS 3.0 DC42 template",
    )
    create.add_argument(
        "--keep-names",
        action="store_true",
        help="Do not convert '-' in host filenames to Lisa '/'",
    )
    create.add_argument(
        "--raw-text",
        action="store_true",
        help="Do not convert .TEXT files to Lisa Workshop text format",
    )

    listing = subparsers.add_parser("list", help="List files in an image")
    listing.add_argument("image", type=Path)
    listing.add_argument("--system", action="store_true", help="Show system files")

    extract = subparsers.add_parser("extract", help="Extract all files")
    extract.add_argument("image", type=Path)
    extract.add_argument("destination", type=Path)
    extract.add_argument("--system", action="store_true", help="Extract system files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "create":
            sources = collect_source_files(
                args.source,
                transform_names=not args.keep_names,
                convert_text=not args.raw_text,
            )
            output = create_image(
                args.template,
                sources,
                args.output,
                progress=lambda message: print(message),
            )
            print(f"Created and verified: {output}")
            return 0

        image = LisaDiskImage.open(args.image)
        if args.command == "list":
            print(
                f"Volume: {image.volume_name} | Free: {image.free_bytes} bytes | "
                f"Checksums: {image.checksum_status}"
            )
            for info in image.list_files(include_system=args.system):
                print(
                    f"{info.file_id:04X}  {info.size:8d}  "
                    f"{info.type_name:7s}  {info.name}"
                )
            return 0

        if args.command == "extract":
            outputs = image.extract_all(
                args.destination,
                include_system=args.system,
                progress=lambda message: print(message),
            )
            print(f"Extracted {len(outputs)} file(s) to {args.destination}")
            return 0
    except (LisaDiskError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
