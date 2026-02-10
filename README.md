# wdiff_html

`wdiff_html.py` is a CLI tool that turns word-level diffs into HTML. It wraps GNU `wdiff` when available and provides a pure‑Python fallback for macOS/Windows. Output includes colored insertions/deletions and optional collapsing of unchanged regions.

## Features
- Word-level diffs rendered as HTML.
- Single file, recursive directory, and git-commit comparisons.
- Collapsible unchanged regions (`--hide`, `-C`).
- Multiple color styles (`style`, `css`, `strike`).
- Pure‑Python fallback (`--python-wdiff`).
- Locale-aware UI strings via gettext.

## Requirements
- Python 3.8+.

- Optional: `wdiff` binary for best fidelity.

- Optional: `GitPython` for `--git` comparisons.

Install prerequisites (examples):

- Debian/Ubuntu: `sudo apt-get install wdiff`

- macOS (Homebrew): `brew install wdiff`

- Git mode: `pip3 install GitPython`

## Usage
Single file diff:
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html
```

Recursive directory diff:
```bash
python3 wdiff_html.py -r dir1 dir2 -o out_dir
```

Git commit diff (new vs parent):
```bash
python3 wdiff_html.py --git <new> -o out_dir
```

Hide unchanged regions (10-word context):
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --hide -C 10
```

Force Python diff engine:
```bash
python3 wdiff_html.py old.txt new.txt -o diff.html --python-wdiff yes
```

## Options Highlights
- `--python-wdiff auto|yes|no`: use Python diff fallback (default `auto`).
- `--color-style style|css|strike`: choose markup style.
- `-N`: treat missing files as empty.
- `-s`: report identical files.

## Testing
Run unit tests:
```bash
python3 -m unittest unittests/test_wdiff_html.py
```

## Notes
- Output paths mirror input structure in recursive mode.
- When using `--hide`, controls are shown only if content is actually collapsed.
