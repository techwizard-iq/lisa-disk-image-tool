# Lisa Disk Image Tool

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status: Alpha](https://img.shields.io/badge/status-alpha-orange.svg)](CHANGELOG.md)

A Windows-friendly Python utility for creating, browsing, and extracting
Apple Lisa LOS 3.0 DiskCopy 4.2 (`.dc42`) floppy images.

The project provides both a Tkinter graphical interface and a command-line
interface. It is aimed at LisaEm users, retrocomputing hobbyists, and
developers moving source files between modern systems and Lisa Workshop.

> This is an unofficial community project. It is not affiliated with or
> endorsed by Apple Inc. Apple and Lisa are trademarks of their respective
> owners.

## Features

- Create a populated 400 KB DC42 image from selected files or a complete
  folder.
- Browse the Lisa catalog and display file ID, size, and type.
- Extract selected files or the full visible catalog.
- Convert modern text files to Lisa Workshop `.TEXT` format:
  - 1024-byte Lisa text header
  - CR line endings
  - 1024-byte text pages with logical lines kept inside page boundaries
  - Per-page NUL padding
- Convert host names such as `MINESWEEPER-MAIN.TEXT` to
  `MINESWEEPER/MAIN.TEXT`.
- Preserve binary files byte-for-byte during round trips.
- Recalculate and verify DC42 data and tag checksums.
- Keep the GUI and filesystem engine separate for future development.

## Important: disk images are not included

This repository intentionally does **not** distribute Apple Lisa operating
system files, blank media images, ROMs, or other copyrighted disk images.

To create a disk, provide your own legally obtained, compatible 400 KB Lisa
LOS 3.0 DC42 blank image. The current writer expects the common blank layout
containing the replaceable `{F7}` catalog entry.

Files matching `*.dc42`, `*.image`, `*.img`, `*.dmg`, and `*.scp` are excluded
by `.gitignore`.

## Requirements

- Python 3.10 or newer
- Tkinter for the GUI (included with the standard Windows Python installer)
- No third-party runtime packages

## Install for development

```powershell
cd lisa-disk-image-tool
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Clone or download the repository first, then run these commands from its
parent folder.

## Run the GUI

After installation:

```powershell
lisa-disk-tool-gui
```

Or directly from a source checkout:

```powershell
Run_Lisa_Disk_Tool.bat
```

In **Create Image**:

1. Select your legally obtained blank `.dc42` template.
2. Select a source folder or add individual files.
3. Choose a different output path.
4. Review the converted Lisa filenames.
5. Click **Build DC42 Image**.

In **Browse / Extract**:

1. Open a supported `.dc42` image.
2. Select one or more catalog entries.
3. Use **Extract Selected** or **Extract All**.

## Command line

Create an image:

```powershell
lisa-disk-tool create SourceFolder Output.dc42 --template Blank.dc42
```

List its files:

```powershell
lisa-disk-tool list Output.dc42
```

Extract all visible files:

```powershell
lisa-disk-tool extract Output.dc42 ExtractedFiles
```

Use `lisa-disk-tool --help` for all options.

## Build a Windows executable

Run:

```powershell
build_windows_exe.bat
```

The executable is written to:

```text
dist\LisaDiskImageTool.exe
```

The executable does not contain a disk image. Users must select their own
compatible blank template.

## Supported format and limitations

Version 0.1.1 supports:

- DiskCopy 4.2 images
- 400 KB GCR media
- 800 sectors with 12-byte tags
- Lisa LOS 3.0 hierarchical filesystem
- The four-sector, single-leaf floppy catalog layout

Current limitations:

- Creation is template-based.
- Creation expects the replaceable `{F7}` entry used by the supported blank
  layout.
- Existing populated images can be browsed and extracted, but not edited
  in-place.
- Desktop-visible Lisa Office System documents require additional metadata and
  are outside the current writer's scope.

## Roadmap

- Add, replace, rename, and delete files in populated images.
- Drag-and-drop support.
- Disk space and allocation-map viewer.
- Better support for additional Lisa filesystem variants.
- Optional Windows installer.
- More filesystem consistency checks.

## Testing

```powershell
python -m unittest discover -s tests -v
```

Tests that require a real Lisa blank image are optional and run only when the
`LISA_BLANK_TEMPLATE` environment variable points to a local image.

## Contributing

Bug reports, test images that can legally be shared, documentation fixes, and
filesystem research are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md)
before opening a pull request.

## Acknowledgements

Development and validation were informed by the Apple Lisa community and by
the behavior of tools and emulators including LisaEm, lisafs, and lisafsh.
These projects are not bundled dependencies.

## AI-assisted development

This project was designed and developed by Sadiq Al-Mohandis (techwizard) with assistance from OpenAI's ChatGPT for code generation, refactoring, documentation, and testing.

All AI-assisted output was reviewed, tested, and integrated by the project maintainer, who remains responsible for the final implementation, maintenance, and releases.

## License

The source code is released under the [MIT License](LICENSE). The license
applies only to this project's code and documentation, not to Apple software,
ROMs, disk images, trademarks, or third-party projects.
