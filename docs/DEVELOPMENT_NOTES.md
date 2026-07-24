# Development notes

Version 0.1.1 intentionally targets a narrow, testable format:

- DiskCopy 4.2 header
- 409,600 bytes of sector data
- 9,600 bytes of 12-byte sector tags
- Lisa LOS 3.0 hierarchical filesystem
- 400 KB floppy layout
- single-leaf catalog

The writer updates:

- file leaders
- file data and sector tags
- S-list entries
- catalog records
- allocation bitmap
- primary and backup MDDF free-space metadata
- DC42 data and tag checksums

Lisa Workshop `.TEXT` files contain a 1024-byte editor header followed by
1024-byte text pages. The writer keeps every CR-terminated logical line inside
one text page and pads the unused remainder of each page with NUL bytes.

The GUI is kept separate from `core.py`. New filesystem features should be
implemented and tested in the core before being exposed in the GUI.
