# wdiff_html

[![Tests](https://github.com/mennucc/wdiff_html/actions/workflows/tests.yml/badge.svg)](https://github.com/mennucc/wdiff_html/actions/workflows/tests.yml)

`wdiff_html.py` is a CLI tool that turns word-level diffs into HTML. It wraps GNU `wdiff` when available and provides a pure-Python fallback when `wdiff` is not installed. Output includes colored insertions/deletions and optional collapsing of unchanged regions.

## Features
- Word-level diffs rendered as HTML.
- Single file, recursive directory, and git-commit comparisons.
- Collapsible unchanged regions (`--hide`, `-C`).
- Multiple color styles (`style`, `css`, `strike`).
- Pure‑Python fallback (`--python-wdiff`).
- Locale-aware UI strings via gettext.

## Requirements
- Python 3.8+.

## Optional enhancements

- `wdiff` binary for best fidelity.

- `GitPython` for `--git` comparisons.

You may want to install these optional components:

- Debian/Ubuntu: `sudo apt-get install wdiff`

- macOS (Homebrew): `brew install wdiff`

- Git mode: `pip3 install GitPython`

## Quick Start For Non-Experts
If you only want to compare two text files and open the result in a browser:

1. Install Python 3.
2. Download `wdiff_html.py`.
3. Put the two files you want to compare in the same folder as `wdiff_html.py`.
4. Run one command from that folder: `python3 wdiff_html.py old.txt new.txt -o diff.html`
5. Open the generated `diff.html` file in your browser.

You do not need to install GNU `wdiff` unless you specifically want to force it with `--python-wdiff no`.

## macOS
Open Terminal and check that Python 3 is available:

```bash
python3 --version
```

If it is not present, install it from python.org or with Homebrew.

Compare two files:

```bash
python3 wdiff_html.py old.txt new.txt -o diff.html
```

Force the built-in Python diff engine:

```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --python-wdiff yes
```

Optional extras:

- Install GNU `wdiff`: `brew install wdiff`
- Install git support: `python3 -m pip install GitPython`

## Windows
Install Python 3 from python.org and enable the "Add Python to PATH" option during installation.

Check that Python is available:

```powershell
py -3 --version
```

Compare two files from PowerShell:

```powershell
py -3 .\wdiff_html.py old.txt new.txt -o diff.html
```

Force the built-in Python diff engine:

```powershell
py -3 .\wdiff_html.py old.txt new.txt -o diff.html --python-wdiff yes
```

If you want git commit comparison support, install `GitPython`:

```powershell
py -3 -m pip install GitPython
```

Notes for Windows users:

- You normally do not need GNU `wdiff`.
- You do not need to put `wdiff_html.py` in `PATH` if you run it from its folder.
- After generating `diff.html`, double-click it to open it in your browser.

## Usage
Single file diff:
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html
```

Recursive directory diff:
```bash
python3 wdiff_html.py -r dir1 dir2 -o out_dir
```

In recursive mode, `-o` must be a directory, not a single HTML file. The program writes one HTML file for each compared file and mirrors the relative directory structure under `out_dir`.

Git commit diff (new vs parent):
```bash
python3 wdiff_html.py --git <new> -o out_dir
```

Git mode behaves like recursive mode on two extracted trees, so here too `-o` must be an output directory.

Hide unchanged regions (10-word context):
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --hide -C 10
```

Force Python diff engine:
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --python-wdiff yes
```

Use GNU `wdiff` only, and fail if it is not installed:
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --python-wdiff no
```

## Some options
- `--python-wdiff auto|yes|no`: use Python diff fallback (default `auto`).
- `--color-style style|css|strike`: choose markup style.
- `-C [N]`: collapse unchanged text and keep `N` words of context; `-C` by itself means 10.
- `-N`: treat missing files as empty.
- `-s`: report identical files.

Use `wdiff_html --help` for the full list of options.

## Testing
Run unit tests:
```bash
python3 -m unittest unittests/test_wdiff_html.py
```

## Troubleshooting
- `python3: command not found` on macOS:
  Install Python 3 from python.org or with Homebrew, then try again with `python3 --version`.

- `py` is not recognized on Windows:
  Reinstall Python and enable "Add Python to PATH", or try `python --version`.

- The script window opens and closes immediately on Windows:
  Open PowerShell first, change to the folder containing `wdiff_html.py`, then run the command there so you can read any error messages.

- `No module named git` or `GitPython` errors:
  Install git support with `python3 -m pip install GitPython` on macOS/Linux or `py -3 -m pip install GitPython` on Windows.

- `wdiff` not installed:
  This is only required if you use `--python-wdiff no`. Otherwise the default `--python-wdiff auto` mode uses the built-in Python fallback.

- The output HTML is generated but does not open automatically:
  Open `diff.html` manually in your browser.

- The files are binary and no HTML diff is produced:
  This tool is mainly for text files. For binary files it reports status instead of generating a word diff.

## Notes
- Output paths mirror input structure in recursive mode.
- In `-r` and `--git` mode, `-o` must point to a directory.
- When using `--hide`, controls are shown only if content is actually collapsed.

## License
BSD 3-Clause, see `LICENSE.txt`.
Copyright (C) 2025-2026 Andrea C. G. Mennucci (Scuola Normale Superiore).
