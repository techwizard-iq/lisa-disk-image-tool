# Repository setup checklist

Use this checklist before the first public push.

## 1. Personalize the repository

- Confirm the copyright name in `LICENSE`.
- Add a GUI screenshot under `docs/screenshots/` and reference it in the
  README when available.

## 2. Verify the public contents

```powershell
git init
git branch -M main
git add .
git status
```

Before committing, confirm that no file ends with:

```text
.dc42
.image
.img
.dmg
.scp
.zip
```

Also confirm there are no ROMs, credentials, API keys, personal data, virtual
environments, or generated `build` and `dist` folders.

## 3. Run tests

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

For a private local integration test with your own template:

```powershell
$env:LISA_BLANK_TEMPLATE="C:\Path\To\blank.dc42"
python -m unittest discover -s tests -v
```

The disk image remains local and is not committed.

## 4. Create the first commit

```powershell
git add .
git commit -m "Initial release: Lisa Disk Image Tool v0.1.0"
```

## 5. Create and push the GitHub repository

Using GitHub CLI:

```powershell
gh auth login
gh repo create lisa-disk-image-tool --public --source=. --remote=origin --push
```

Suggested description:

```text
A Windows-friendly Python tool for creating, browsing, and extracting Apple Lisa LOS 3.0 DC42 floppy images.
```

Suggested topics:

```text
apple-lisa
retrocomputing
disk-image
dc42
lisaem
python
tkinter
emulation
```

## 6. Repository settings

- Enable Issues.
- Enable Discussions if community questions become frequent.
- Keep branch protection optional until the first contributor arrives.
- Require the `Tests` workflow before merging pull requests once branch
  protection is enabled.
- Enable private vulnerability reporting if available.

## 7. First release

1. Open **Actions** and run **Build Windows executable**, or push a `v0.1.0`
   tag.
2. Download the Windows artifact after the workflow succeeds.
3. Create a draft GitHub Release using tag `v0.1.0`.
4. Attach the executable in a ZIP and a SHA-256 checksum file.
5. Review the release notes, then publish.

Do not attach a blank disk template or any Apple software to the release.
