# Contributing

Thank you for helping improve Lisa Disk Image Tool.

## Before opening an issue

- Confirm the image is a 400 KB DiskCopy 4.2 image with 12-byte tags.
- Do not attach Apple operating system images, ROMs, or copyrighted software.
- Remove personal or proprietary files from screenshots and logs.
- Include the Python version, operating system, and exact error message.

## Development setup

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Pull requests

1. Create a focused branch.
2. Keep unrelated changes out of the pull request.
3. Add or update tests when changing filesystem behavior.
4. Update the documentation and changelog when user-facing behavior changes.
5. Confirm that no disk images, ROMs, credentials, or generated build files
   are staged.

Suggested commit style:

```text
fix: preserve final binary sector length
feat: add catalog entry replacement
docs: clarify blank-template requirements
test: cover Lisa filename conversion
```

## Disk-image policy

Do not commit or upload:

- `.dc42`, `.image`, `.img`, `.dmg`, or `.scp` files
- Apple Lisa operating system files
- ROM images
- software whose redistribution terms are unknown

Small synthetic fixtures containing no third-party code may be considered in a
future pull request if their origin and license are documented.

