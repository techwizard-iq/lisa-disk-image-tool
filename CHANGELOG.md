# Changelog

All notable changes to this project are documented in this file.

The project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned

- Direct editing of populated images.
- Drag-and-drop support.
- Additional Lisa filesystem validation.

## [0.1.1] - 2026-07-24

### Fixed

- Prevented logical lines in Lisa Workshop `.TEXT` files from crossing
  1024-byte text-page boundaries. Split lines could be misread as invalid
  source code by the Lisa Pascal Compiler.
- Removed NUL padding from each text page during extraction instead of only
  trimming the end of the complete file.

### Added

- Regression tests for text-page boundaries, oversized lines, and Workshop
  indentation decoding.

## [0.1.0] - 2026-07-24

### Added

- Tkinter GUI for creating, browsing, and extracting DC42 images.
- Command-line interface with `create`, `list`, and `extract` commands.
- Lisa Workshop `.TEXT` conversion.
- Binary file round-trip support.
- Lisa filename conversion and validation.
- DC42 data and tag checksum validation.
- English and Arabic documentation.
- Windows PyInstaller build script.

### Security and distribution

- Disk images and Apple software are intentionally excluded.
- Users must provide their own legally obtained blank template.
