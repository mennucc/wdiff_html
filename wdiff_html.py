#!/usr/bin/env python3

"""
Script to generate HTML diff output from wdiff with colored changes
Supports recursive directory comparison similar to diff -r
Usage: python wdiff-html.py [options] old_file new_file
       python wdiff-html.py [options] -r old_dir new_dir -o output_dir
"""

import sys
import subprocess
import os
import argparse
import tempfile
import shutil
import filecmp
from pathlib import Path
import html
import re
import gettext
import locale
import difflib

import logging, logging.handlers
logger = logging.getLogger(__name__)

try:
    import git #GitPython
except ImportError:
    git = None

LOCALE_DOMAIN = "wdiff_html"
LOCALE_DIR = Path(__file__).resolve().with_name("locale")


def init_gettext():
    """Configure gettext and return the active translation function."""
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error as exc:
        logger.debug("Locale not set, falling back to default: %s", exc)
    try:
        translation = gettext.translation(LOCALE_DOMAIN, localedir=LOCALE_DIR, fallback=True)
    except Exception as exc:
        logger.debug("Falling back to NullTranslations: %s", exc)
        translation = gettext.NullTranslations()
    return translation.gettext


#def _(s): return s

_ = init_gettext()

HTML_TEMPLATE_HEAD = """<!DOCTYPE html>
<html lang="{lang}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
"""

HTML_TEMPLATE_CSS = """
    <style>
        .wdiff_deleted {
            background-color: #ffdddd;
            color: #aa0000;
        }
        .wdiff_added {
            background-color: #ddffdd;
            color: #00aa00;
        }
        .wdiff_hidden-block {
            display: none;
        }
        .wdiff_toggle-btn {
            margin: 0 4px;
            padding: 2px 6px;
            border: 1px solid #666;
            background: #eee;
            cursor: pointer;
        }
        .wdiff_controls {
            margin: 10px 0;
        }
    </style>
"""
HTML_TEMPLATE_JS = """
    <script>
    function toggleHidden(id) {
        var el = document.getElementById(id);
        if (!el) return null;
        var isHidden = el.style.display === 'none' ||
            (el.style.display === '' && window.getComputedStyle(el).display === 'none');
        var newDisplay = isHidden ? 'inline' : 'none';
        el.style.display = newDisplay;
        return newDisplay === 'inline';
    }
    function toggleSingle(btn) {
        var id = btn.getAttribute('data-target');
        var shown = toggleHidden(id);
        if (shown === null) return;
        btn.style.display = shown ? 'none' : 'inline-block';
    }
    function showAll() {
        document.querySelectorAll('.wdiff_hidden-block').forEach(function(el) { el.style.display = 'inline'; });
        document.querySelectorAll('[data-ellipsis]').forEach(function(btn) { btn.style.display = 'none'; });
    }
    function hideAll() {
        document.querySelectorAll('.wdiff_hidden-block').forEach(function(el) { el.style.display = 'none'; });
        document.querySelectorAll('[data-ellipsis]').forEach(function(btn) { btn.style.display = 'inline-block'; });
    }
    </script>
"""
HTML_TEMPLATE_BODY = _("""
   <h1>Word Diff</h1>
{metadata_section}

Difference between
    <pre>
{old_file}
    </pre>
and
    <pre>
{new_file}
    </pre>

   <h2>Word Diff Results</h2>
{controls_section}
<pre>
{diff_content}
    </pre>
""")

HTML_COLLAPSE_BUTTON = \
"""{prefix}<span class="wdiff_toggle-btn" data-ellipsis="1" data-target="{hid}" onclick="toggleSingle(this)">[…]</span><span id="{hid}" class="wdiff_hidden-block">{middle}</span>{suffix}"""


def check_wdiff_installed():
    """Check if wdiff is installed and available."""
    try:
        subprocess.run(['wdiff', '--version'],
                      capture_output=True,
                      check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def is_binary_file(filepath):
    """Check if a file is binary."""
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(8192)
            # Check for null bytes which indicate binary
            return b'\x00' in chunk
    except Exception:
        return False

def escape_html_in_file(input_file, output_file):
    """
    Read input file, escape HTML special characters, write to output file.
    """
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Escape HTML special characters
        escaped_content = html.escape(content, quote=True)

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(escaped_content)

        return True
    except UnicodeDecodeError:
        # File is not text or has encoding issues
        return False
    except Exception as e:
        print(f"Error processing file {input_file}: {e}", file=sys.stderr)
        return False

def files_are_identical(file1, file2):
    """Return True if both files exist and have identical binary content."""
    if not (os.path.exists(file1) and os.path.exists(file2)):
        return False
    try:
        return filecmp.cmp(file1, file2, shallow=False)
    except OSError:
        return False


def _collapse_segment(segment, ctx_words, hidden_id, html_collapse_button = HTML_COLLAPSE_BUTTON):
    """Collapse middle of an unchanged segment leaving context words visible."""
    # Identify word spans (non-whitespace sequences)
    words = list(re.finditer(r'\S+', segment))
    total_words = len(words)
    if total_words <= 2 * ctx_words or total_words == 0:
        return segment, hidden_id
    # Determine cut points
    prefix_end = words[min(ctx_words, total_words) - 1].end()
    suffix_start = words[max(total_words - ctx_words, 0)].start()
    prefix = segment[:prefix_end]
    middle = segment[prefix_end:suffix_start]
    suffix = segment[suffix_start:]
    hid = f"hidden-{hidden_id}"
    hidden_id += 1
    collapsed = html_collapse_button.format(**(locals()))
    return collapsed, hidden_id


def collapse_unchanged_regions(diff_content, ctx_words, html_collapse_button = HTML_COLLAPSE_BUTTON):
    """Collapse long unchanged regions, keeping context around changes."""
    # Split diff content into unchanged and changed spans
    parts = re.split(r'(</?span[^>]*>)', diff_content)
    rebuilt = []
    hidden_id = 0
    in_span = False
    buffer = ''
    for part in parts:
        if part.startswith('<span'):
            # flush buffer of unchanged text before entering a span
            if buffer:
                collapsed, hidden_id = _collapse_segment(buffer, ctx_words, hidden_id, html_collapse_button)
                rebuilt.append(collapsed)
                buffer = ''
            rebuilt.append(part)
            in_span = True
        elif part.startswith('</span'):
            rebuilt.append(part)
            in_span = False
        else:
            if in_span:
                rebuilt.append(part)
            else:
                buffer += part
    if buffer:
        collapsed, hidden_id = _collapse_segment(buffer, ctx_words, hidden_id, html_collapse_button)
        rebuilt.append(collapsed)
    collapsed_text = ''.join(rebuilt)
    return collapsed_text, hidden_id > 0


def _wdiff_tags(color_mode):
    if color_mode == 'strike':
        return '<strike>', '</strike>', '<b>', '</b>'
    if color_mode == 'css':
        return '<span class="wdiff_deleted">', '</span>', '<span class="wdiff_added">', '</span>'
    # default: inline styles
    return (
        '<span style="color:rgb(150,10,10)">',
        '</span>',
        '<span style="color:rgb(10,150,10)">',
        '</span>'
    )


def run_wdiff_python(old_file, new_file, color_mode='style', pattern=None):
    """Pure-Python word diff fallback, returns HTML-marked output."""
    if pattern is None:
        pattern = r'\s+|\w+|[^\s\w]+'
    try:
        with open(old_file, 'r', encoding='utf-8') as fh:
            old_text = fh.read()
        with open(new_file, 'r', encoding='utf-8') as fh:
            new_text = fh.read()
    except OSError as exc:
        print(_(f"Error reading files: {exc}"), file=sys.stderr)
        return None, None

    if old_text == new_text:
        return old_text, True

    del_open, del_close, add_open, add_close = _wdiff_tags(color_mode)

    # Tokenize into whitespace and non-whitespace to preserve spacing

    old_tokens = re.findall(pattern, old_text, flags=re.UNICODE)
    new_tokens = re.findall(pattern, new_text, flags=re.UNICODE)

    sm = difflib.SequenceMatcher(None, old_tokens, new_tokens)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            out.append(''.join(old_tokens[i1:i2]))
        elif tag == 'delete':
            chunk = ''.join(old_tokens[i1:i2])
            if chunk:
                out.append(del_open + chunk + del_close)
        elif tag == 'insert':
            chunk = ''.join(new_tokens[j1:j2])
            if chunk:
                out.append(add_open + chunk + add_close)
        elif tag == 'replace':
            del_chunk = ''.join(old_tokens[i1:i2])
            add_chunk = ''.join(new_tokens[j1:j2])
            if del_chunk:
                out.append(del_open + del_chunk + del_close)
            if add_chunk:
                out.append(add_open + add_chunk + add_close)

    return ''.join(out), False


def run_wdiff(old_file, new_file, wdiff_options, color_mode='style', python_wdiff='auto'):
    """Run wdiff with HTML markup options."""
    try:
        if python_wdiff == 'yes':
            return run_wdiff_python(old_file, new_file, color_mode=color_mode)
        if python_wdiff == 'auto' and not check_wdiff_installed():
            return run_wdiff_python(old_file, new_file, color_mode=color_mode)

        # Build wdiff command with options
        cmd = ['wdiff']
        cmd.extend(wdiff_options)
        del_open, del_close, add_open, add_close = _wdiff_tags(color_mode)
        cmd.extend([
            '-w', del_open,
            '-x', del_close,
            '-y', add_open,
            '-z', add_close,
        ])
        cmd.extend([
            old_file,
            new_file
        ])

        # the files given to wdiff are UTF-8 (see escape_html_in_file): decode its
        # output as UTF-8, not with the encoding of the locale (e.g. LANG=C)
        result = subprocess.run(cmd, capture_output=True, text=True,
                                encoding='utf-8', errors='replace')

        # wdiff returns:
        # 0 - no differences
        # 1 - differences found
        # 2 - error
        if result.returncode in (0, 1):
            return result.stdout, result.returncode == 0
        else:
            print(_(f"Error running wdiff: {result.stderr}"), file=sys.stderr)
            return None, None
    except FileNotFoundError:
        if python_wdiff == 'auto':
            return run_wdiff_python(old_file, new_file, color_mode=color_mode)
        print(_("Error: wdiff command not found"), file=sys.stderr)
        return None, None


def process_file_pair_body(old_file, new_file, wdiff_options, args,
                      display_old=None, display_new=None, html_template=HTML_TEMPLATE_BODY, html_collapse_button = HTML_COLLAPSE_BUTTON):
    """Process a single pair of files and generate HTML diff."""

    report_identical_files = getattr(args, 'report_identical_files', False)
    treat_absent_as_empty = getattr(args, 'treat_absent_as_empty', False)

    old_exists = os.path.exists(old_file)
    new_exists = os.path.exists(new_file)

    if not old_exists and not new_exists:
        return 'error', _(f"Error: Neither {old_file} nor {new_file} exists")

    is_old_binary = old_exists and is_binary_file(old_file)
    is_new_binary = new_exists and is_binary_file(new_file)

    if is_old_binary or is_new_binary:
        if old_exists and new_exists:
            if files_are_identical(old_file, new_file):
                return 'identical', _(f"Files {old_file} and {new_file} are identical")
            else:
                return 'binaries_differ', _(f"Binary files {old_file} and {new_file} differ")
        else:
            present_file = new_file if new_exists else old_file
            if not treat_absent_as_empty:
                return 'absent', _(f"Only in {os.path.dirname(present_file)}: {os.path.basename(present_file)}")

    # Create temporary files for HTML-escaped content
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as tmp_old, \
         tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as tmp_new:

        tmp_old_path = tmp_old.name
        tmp_new_path = tmp_new.name

    try:
        if not old_exists:
            # Handle missing old file
            if not treat_absent_as_empty:
                return 'absent', _(f"Only in {os.path.dirname(new_file)}: {os.path.basename(new_file)}")
            open(tmp_old_path, 'w').close()
        else:
            if not escape_html_in_file(old_file, tmp_old_path):
                return 'error', _(f"Error: Could not process {old_file} (binary or encoding issue)")

        if not new_exists:
            if not treat_absent_as_empty:
                return 'absent', _(f"Only in {os.path.dirname(old_file)}: {os.path.basename(old_file)}")
            open(tmp_new_path, 'w').close()
        else:
            if not escape_html_in_file(new_file, tmp_new_path):
                return 'error', _(f"Error: Could not process {new_file} (binary or encoding issue)")

        # Run wdiff on escaped temporary files
        color_mode = getattr(args, 'color_style', 'style')
        python_wdiff = getattr(args, 'python_wdiff', 'auto')
        diff_content, files_identical = run_wdiff(
            tmp_old_path,
            tmp_new_path,
            wdiff_options,
            color_mode=color_mode,
            python_wdiff=python_wdiff,
        )

        # possibly collapse identical stuff
        controls_section = (
            '  <div class="wdiff_controls">'
            f'<button class="wdiff_toggle-btn" onclick="hideAll()">{_("Hide all")}</button>'
            f'<button class="wdiff_toggle-btn" onclick="showAll()">{_("Show all")}</button>'
            '</div>\n'
        )
        controls_section = getattr(args, 'controls_section', controls_section)
        #
        if diff_content and getattr(args, 'hide_equal', False):
            diff_content, has_hidden = collapse_unchanged_regions(diff_content, args.context, html_collapse_button)
            if not  has_hidden:
                controls_section = ''

        if diff_content is None:
            # callers unpack (status, text)
            return 'error', _("Error: could not compute the differences")

        # Handle identical files
        if files_identical:
            return 'identical', _(f"Files {old_file} and {new_file} are identical")

        metadata_section = getattr(args, 'diff_metadata', '')

        if metadata_section:
            metadata_section = f'   <p class="commit-meta">{html.escape(metadata_section)}</p>\n'

        # Generate HTML output
        html_output = html_template.format(
            diff_content=diff_content,
            old_file=html.escape(display_old or old_file),
            new_file=html.escape(display_new or new_file),
            metadata_section=metadata_section,
            controls_section=controls_section
        )
        return 'diff', html_output
    except Exception as E:
        logger.error(E)
        return 'error', str(E)
    finally:
        # Clean up temporary files
        try:
            os.unlink(tmp_old_path)
            os.unlink(tmp_new_path)
        except:
            pass

def process_file_pair(old_file, new_file, output_file, wdiff_options, args,
                      display_old=None, display_new=None):

    status, html_output = process_file_pair_body(old_file, new_file, wdiff_options, args,
                           display_old, display_new, html_template=HTML_TEMPLATE_BODY)

    report_identical_files = getattr(args, 'report_identical_files', False)

    if not html_output:
        return False

    if status == 'error':
        print(html_output, file=sys.stderr)
        return False

    if status == 'identical':
        if report_identical_files:
            print(html_output)
        return False

    if status in ('binaries_differ', 'absent'):
        print(html_output)
        return False

    page_title = _("Word Diff")
    lang_attr = (locale.getlocale()[0] or "en").replace("_", "-")
    html_page = HTML_TEMPLATE_HEAD.format(title=page_title, lang=lang_attr) + HTML_TEMPLATE_CSS + HTML_TEMPLATE_JS + "</head><body>" + html_output + "</body></html>"

    # Write output
    if isinstance(output_file, (str, Path)):
        # Check if file exists and -f is not given
        if os.path.exists(output_file) and not args.force:
            print(_(f"Error: Output file {output_file} already exists. Use -f to overwrite."), file=sys.stderr)
            return False
        os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_page)
    elif hasattr(output_file, 'write'):
        output_file.write(html_page)
    else: # is this a good idea?
        print(html_page)

    return True



def collect_files_recursive(directory):
    """Recursively collect all files in a directory with their relative paths."""
    files = {}
    dir_path = Path(directory)
    for file_path in dir_path.rglob('*'):
        if file_path.is_file():
            rel_path = file_path.relative_to(dir_path)
            files[str(rel_path)] = str(file_path)
    return files

def process_recursive(old_dir, new_dir, output_dir, wdiff_options, args):
    """Process two directories recursively."""

    if not os.path.isdir(old_dir):
        logger.error("Error: %s is not a directory", old_dir)
        return False

    if not os.path.isdir(new_dir):
        logger.error("Error: %s is not a directory", new_dir)
        return False

    if not output_dir:
        logger.error("Error: -o OUTDIR must be specified with -r option")
        return False

    # Collect all files from both directories
    old_files = collect_files_recursive(old_dir)
    new_files = collect_files_recursive(new_dir)

    # Get union of all relative paths
    all_rel_paths = set(old_files.keys()) | set(new_files.keys())

    files_processed = 0

    for rel_path in sorted(all_rel_paths):
        old_file = old_files.get(rel_path)
        new_file = new_files.get(rel_path)

        # Construct paths
        if old_file is None:
            old_file = os.path.join(old_dir, rel_path)
        if new_file is None:
            new_file = os.path.join(new_dir, rel_path)

        output_file = os.path.join(output_dir, rel_path + '.html')

        try:
            display_old = old_file
            display_new = new_file
            if getattr(args, 'git_display_prefix_old', None):
                display_old = f"{args.git_display_prefix_old} {rel_path}"
            if getattr(args, 'git_display_prefix_new', None):
                display_new = f"{args.git_display_prefix_new} {rel_path}"

            if process_file_pair(old_file, new_file, output_file, wdiff_options, args, display_old, display_new):
                files_processed += 1
                print(f"Generated: {output_file}")
        except Exception as e:
            logger.error("Error processing %s: %s", rel_path, e)
            continue

    if files_processed == 0:
        print(_("No differences found or no files processed"))
    return True

def validate_wdiff_options(args):
    """Validate and collect wdiff options to pass through."""
    wdiff_options = []

    # These options are valid for wdiff
    if args.ignore_case:
        wdiff_options.append('-i')
    if args.no_deleted:
        wdiff_options.append('-1')
    if args.no_inserted:
        wdiff_options.append('-2')
    if args.no_common:
        wdiff_options.append('-3')
    if args.avoid_wraps:
        wdiff_options.append('-n')

    return wdiff_options

def extract_git(repo, commit, in_path=None):
    """Extract the given commit/tree-ish into a temporary directory."""
    if commit is None:
        raise ValueError("Commit reference is required for extraction")
    if not hasattr(commit, 'tree'):
        commit = repo.commit(commit)
        commit_obj = commit
    else:
        commit_obj = commit

    tmpdir = tempfile.mkdtemp(prefix='wdiff_git_')

    try:
        for entry in commit_obj.tree.traverse():
            rel_path = entry.path
            target_path = os.path.join(tmpdir, rel_path)

            if in_path is not None:
                if not rel_path.startswith(in_path):
                    continue

            if entry.type == 'tree':
                os.makedirs(target_path, exist_ok=True)
                continue

            if entry.type != 'blob':
                # Skip entries we don't know how to materialize (e.g. submodules)
                continue

            parent_dir = os.path.dirname(target_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            data = entry.data_stream.read()

            # a symlink becomes a file holding its target, as `git diff` shows it:
            # a real symlink would be followed, and the diff of an untrusted
            # repository could copy any local file into the HTML output
            with open(target_path, 'wb') as fh:
                fh.write(data)
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise

    return tmpdir

def main(argv):
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description=_('Generate HTML diff output from wdiff with colored changes'),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_("""
Examples:
  %(prog)s file1.txt file2.txt -o output.html
  %(prog)s -r dir1 dir2 -o output_dir
  %(prog)s --git OLD NEW -o output_dir
  %(prog)s -i -s file1.txt file2.txt -o output.html
In recursive and git mode, -o must point to an output directory. One HTML file is written for each compared file, mirroring its relative path.
        """)
    )

    parser.add_argument('old', nargs='?', default=None,
                       help=_('Old file or directory or commit (defaults to new^ in --git mode)'))
    parser.add_argument('new', help=_('New file or directory or commit'))
    parser.add_argument('-o', '--output', dest='output',
                       help=_('Output HTML file, or output directory in -r/--git mode'))
    parser.add_argument('--git',  action='store_true',
                       help=_('Compare git commits'))
    parser.add_argument('-r', '--recursive', action='store_true',
                       help=_('Recursively compare directories'))
    parser.add_argument('-N', '--treat-absent-as-empty', action='store_true',
                       help=_('Treat absent files as empty'))
    parser.add_argument('-s', '--report-identical-files', action='store_true',
                       help=_('Report when files are identical'))
    parser.add_argument('-f', '--force', action='store_true',
                       help=_('Force overwrite of existing output files'))

    # wdiff options to pass through
    parser.add_argument('-1', '--no-deleted', action='store_true',
                       help=_('Inhibit output of deleted words'))
    parser.add_argument('-2', '--no-inserted', action='store_true',
                       help=_('Inhibit output of inserted words'))
    parser.add_argument('-3', '--no-common', action='store_true',
                       help=_('Inhibit output of common words'))
    parser.add_argument('-i', '--ignore-case', action='store_true',
                       help=_('Ignore case differences'))
    parser.add_argument('-n', '--avoid-wraps', action='store_true',
                       help=_('Avoid wrapping words'))
    parser.add_argument('--report-binary-files', action='store_true',
                       help=_('Report binary file differences (otherwise they are skipped)'))
    parser.add_argument('--hide', dest='hide_equal', action='store_true',
                       help=_('Hide identical parts behind a toggle'))
    parser.add_argument('-C', '--context', nargs='?', type=int, const=10, default=None,
                       help=_('Number of context words around differences (implies --hide; default: 10)'))
    parser.add_argument('--color-style', dest='color_style',
                       choices=['style', 'css', 'strike'], default='style',
                       help=_('Markup style for differences: style, css, or strike (default: style)'))
    parser.add_argument('--python-wdiff', dest='python_wdiff',
                       choices=['auto', 'yes', 'no'], default='auto',
                       help=_('Use the Python diff engine: auto (fallback), yes, or no'))

    args = parser.parse_args(argv)
    if args.context is not None and args.context < 0:
        args.context = 10
    if args.context is not None:
        args.hide_equal = True
    elif args.hide_equal:
        args.context = 10

    # Check if wdiff is installed (only required when explicitly disabled)
    if args.python_wdiff == 'no' and not check_wdiff_installed():
        print(_("Error: wdiff is not installed."
                "Install it with: sudo apt-get install wdiff (Debian/Ubuntu)"),
              file=sys.stderr)
        print("              or: brew install wdiff (macOS)", file=sys.stderr)
        return False

    # Validate wdiff options
    wdiff_options = validate_wdiff_options(args)

    # Process files or directories

    if args.git:
        if git is None:
            print(_("Error: `python-git` is not installed\n"
                    "Install it with: sudo apt-get install python3-git (Debian/Ubuntu)\n"
                    "        or with: `pip3 install GitPython`\n")
                  , file=sys.stderr)
            return False
        repo = git.Repo('.', search_parent_directories=True)
        try:
            commit_new = repo.commit(args.new)
        except Exception as exc:
            print(_(f"Error: Invalid git reference for new commit '{args.new}': {exc}"), file=sys.stderr)
            return False

        if args.old is None:
            if not commit_new.parents:
                print(_(f"Error: Commit '{args.new}' has no parent to diff against"), file=sys.stderr)
                return False
            commit_old = commit_new.parents[0]
        else:
            try:
                commit_old = repo.commit(args.old)
            except Exception as exc:
                print(_(f"Error: Invalid git reference for old commit '{args.old}': {exc}"), file=sys.stderr)
                return False

        author = commit_new.author.name if commit_new.author else "Unknown"
        email = commit_new.author.email if commit_new.author else ""
        date_str = commit_new.committed_datetime.isoformat()
        sha_short = commit_new.hexsha[:8]
        sha_old_short = commit_old.hexsha[:8]
        author_part = author if not email else f"{author} <{email}>"
        args.diff_metadata = f"Commit {sha_short} by {author_part} on {date_str}"
        args.git_display_prefix_old = f"commit {sha_old_short} file"
        args.git_display_prefix_new = f"commit {sha_short} file"

        tmp_old = extract_git(repo, commit_old)
        tmp_new = extract_git(repo, commit_new)
        try:
            if not process_recursive(tmp_old, tmp_new, args.output, wdiff_options, args):
                return False
        finally:
            shutil.rmtree(tmp_old, ignore_errors=True)
            shutil.rmtree(tmp_new, ignore_errors=True)
    elif args.recursive:
        if args.old is None:
            print(_("Error: Old directory path must be provided for recursive comparison"), file=sys.stderr)
            return False
        if not process_recursive(args.old, args.new, args.output, wdiff_options, args):
            return False
    else:
        # Single file mode
        if args.old is None:
            print(_("Error: Old file path must be provided"), file=sys.stderr)
            return False
        if not os.path.isfile(args.old):
            print(_(f"Error: File '{args.old}' not found"), file=sys.stderr)
            return False

        if not os.path.isfile(args.new):
            print(_(f"Error: File '{args.new}' not found"), file=sys.stderr)
            return False

        process_file_pair(args.old, args.new, args.output, wdiff_options, args)
    return True

if __name__ == '__main__':
    #
    r = main(sys.argv[1:])
    sys.exit(0 if r else 1)
