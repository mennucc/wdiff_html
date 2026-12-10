#!/usr/bin/env python3

import os
import sys
import shutil
import contextlib
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# Add parent directory to path so we can import the script directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wdiff_html

WDIFF_AVAILABLE = shutil.which("wdiff") is not None
if not WDIFF_AVAILABLE:
    print("Warning: wdiff not installed; using mocks for tests.", file=sys.stderr)

class TestMockWdiffHtml(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.base = base = Path(self.tmpdir.name)
        self.old_file = base / "old.txt"
        self.new_file = base / "new.txt"
        self.output_file = base / "out.html"
        self.old_file.write_text("alpha beta gamma\n", encoding="utf-8")
        self.new_file.write_text("alpha beta delta\n", encoding="utf-8")
        self.args = types.SimpleNamespace(
            report_identical_files=False,
            treat_absent_as_empty=False,
            force=True,
            hide_equal=True,
            context=10,
            diff_metadata="meta",
            controls_section=(
                '   <div class="wdiff_controls">'
                '<button class="wdiff_toggle-btn" onclick="hideAll()">Nascondi tutto</button>'
                '<button class="wdiff_toggle-btn" onclick="showAll()">Mostra tutto</button>'
                "</div>\n"
            ),
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_js_selectors_use_prefixed_class(self):
        js = wdiff_html.HTML_TEMPLATE_JS
        self.assertIn(".wdiff_hidden-block", js)
        self.assertNotIn(".hidden-block", js.replace(".wdiff_hidden-block", ""))

    def test_collapse_segment_uses_prefixed_classes(self):
        collapsed, next_id = wdiff_html._collapse_segment("one two three four", ctx_words=1, hidden_id=0)
        self.assertIn('class="wdiff_toggle-btn"', collapsed)
        self.assertIn('class="wdiff_hidden-block"', collapsed)
        self.assertEqual(next_id, 1)

        
    def maybe_mock_run_wdiff(self, return_value):
        if WDIFF_AVAILABLE:
            return contextlib.nullcontext()
        return mock.patch("wdiff_html.run_wdiff", return_value=return_value)

    def maybe_mock_check_wdiff_installed(self):
        if WDIFF_AVAILABLE:
            return contextlib.nullcontext()
        return mock.patch("wdiff_html.check_wdiff_installed", return_value=True)

    def assert_has_style_markup(self, html_output):
        self.assertIn("color:rgb(150,10,10)", html_output)
        self.assertIn("color:rgb(10,150,10)", html_output)

    def assert_has_css_markup(self, html_output):
        self.assertIn("wdiff_deleted", html_output)
        self.assertIn("wdiff_added", html_output)

    def assert_has_strike_markup(self, html_output):
        self.assertIn("<strike>", html_output)
        self.assertIn("</strike>", html_output)
        self.assertIn("<b>", html_output)
        self.assertIn("</b>", html_output)


    def test_process_file_pair_body_returns_diff(self):
        return_value = (
            '<span style="color:rgb(150,10,10)">gamma</span> '
            '<span style="color:rgb(10,150,10)">delta</span>',
            False,
        )
        with self.maybe_mock_run_wdiff(return_value):
            status, html_output = wdiff_html.process_file_pair_body(
                str(self.old_file),
                str(self.new_file),
                ["-i"],
                self.args,
                display_old="old",
                display_new="new",
            )
        self.assertEqual(status, "diff")
        self.assert_has_style_markup(html_output)
        self.assertIn("old", html_output)
        self.assertIn("new", html_output)

    def test_process_file_pair_writes_html_file(self):
        return_value = (
            '<span style="color:rgb(150,10,10)">gamma</span> '
            '<span style="color:rgb(10,150,10)">delta</span>',
            False,
        )
        with self.maybe_mock_run_wdiff(return_value):
            ok = wdiff_html.process_file_pair(
                str(self.old_file),
                str(self.new_file),
                str(self.output_file),
                [],
                self.args,
                display_old="old",
                display_new="new",
            )
        self.assertTrue(ok)
        content = self.output_file.read_text(encoding="utf-8")
        self.assertIn("<html", content)
        self.assert_has_style_markup(content)
        self.assertIn("wdiff_toggle-btn", content)

    def test_main_single_file_path(self):
        with self.maybe_mock_check_wdiff_installed(), self.maybe_mock_run_wdiff(("<span>diff</span>", False)):
            ret = wdiff_html.main(
                [
                    str(self.old_file),
                    str(self.new_file),
                    "-o",
                    str(self.output_file),
                    "--hide",
                    "-C",
                    "5",
                ]
            )
        self.assertTrue(ret)
        self.assertTrue(self.output_file.exists())

    def test_run_wdiff_style_mode(self):
        if not WDIFF_AVAILABLE:
            with mock.patch("subprocess.run") as mock_run:
                mock_run.return_value = types.SimpleNamespace(returncode=1, stdout="style", stderr="")
                output, identical = wdiff_html.run_wdiff(
                    str(self.old_file),
                    str(self.new_file),
                    [],
                    color_mode="style",
                    python_wdiff="no",
                )
                self.assertEqual(output, "style")
                self.assertFalse(identical)
                cmd = mock_run.call_args[0][0]
                self.assertIn('<span style="color:rgb(150,10,10)">', cmd)
                self.assertIn('<span style="color:rgb(10,150,10)">', cmd)
        else:
            output, identical = wdiff_html.run_wdiff(
                str(self.old_file),
                str(self.new_file),
                [],
                color_mode="style",
            )
            self.assertFalse(identical)
            self.assertIn('<span style="color:rgb(150,10,10)">', output)
            self.assertIn('<span style="color:rgb(10,150,10)">', output)

    def test_run_wdiff_css_mode(self):
        if not WDIFF_AVAILABLE:
            with mock.patch("subprocess.run") as mock_run:
                mock_run.return_value = types.SimpleNamespace(returncode=1, stdout="css", stderr="")
                output, identical = wdiff_html.run_wdiff(
                    str(self.old_file),
                    str(self.new_file),
                    [],
                    color_mode="css",
                    python_wdiff="no",
                )
                self.assertEqual(output, "css")
                self.assertFalse(identical)
                cmd = mock_run.call_args[0][0]
                self.assertIn('<span class="wdiff_deleted">', cmd)
                self.assertIn('<span class="wdiff_added">', cmd)
        else:
            output, identical = wdiff_html.run_wdiff(
                str(self.old_file),
                str(self.new_file),
                [],
                color_mode="css",
            )
            self.assertFalse(identical)
            self.assertIn('<span class="wdiff_deleted">', output)
            self.assertIn('<span class="wdiff_added">', output)

    def test_run_wdiff_strike_mode(self):
        if not WDIFF_AVAILABLE:
            with mock.patch("subprocess.run") as mock_run:
                mock_run.return_value = types.SimpleNamespace(returncode=1, stdout="strike", stderr="")
                output, identical = wdiff_html.run_wdiff(
                    str(self.old_file),
                    str(self.new_file),
                    [],
                    color_mode="strike",
                    python_wdiff="no",
                )
                self.assertEqual(output, "strike")
                self.assertFalse(identical)
                cmd = mock_run.call_args[0][0]
                self.assertIn("<strike>", cmd)
                self.assertIn("</strike>", cmd)
                self.assertIn("<b>", cmd)
                self.assertIn("</b>", cmd)
        else:
            output, identical = wdiff_html.run_wdiff(
                str(self.old_file),
                str(self.new_file),
                [],
                color_mode="strike",
            )
            self.assertFalse(identical)
            self.assertIn("<strike>", output)
            self.assertIn("</strike>", output)
            self.assertIn("<b>", output)
            self.assertIn("</b>", output)

    def test_main_recursive_dirs(self):
        output_dir = self.base / "lorem_out"
        with self.maybe_mock_check_wdiff_installed(), self.maybe_mock_run_wdiff(
            (
                '<span style="color:rgb(150,10,10)">gamma</span> '
                '<span style="color:rgb(10,150,10)">delta</span>',
                False,
            )
        ):
            ret = wdiff_html.main(
                [
                    str(Path(__file__).parent / "dir1"),
                    str(Path(__file__).parent / "dir2"),
                    "-r",
                    "-o",
                    str(output_dir),
                    "--hide",
                    "-C",
                    "5",
                    "--python-wdiff",
                    "auto",
                ]
            )
        self.assertTrue(ret)
        generated = output_dir / "lorem.txt.html"
        self.assertTrue(generated.exists())
        content = generated.read_text(encoding="utf-8")
        self.assertIn("wdiff_", content)

    def test_python_wdiff_fallback_style(self):
        output, identical = wdiff_html.run_wdiff(
            str(self.old_file),
            str(self.new_file),
            [],
            color_mode="style",
            python_wdiff="yes",
        )
        self.assertFalse(identical)
        self.assertIn("color:rgb(150,10,10)", output)
        self.assertIn("color:rgb(10,150,10)", output)

    def test_python_wdiff_fallback_css(self):
        output, identical = wdiff_html.run_wdiff(
            str(self.old_file),
            str(self.new_file),
            [],
            color_mode="css",
            python_wdiff="yes",
        )
        self.assertFalse(identical)
        self.assertIn("wdiff_deleted", output)
        self.assertIn("wdiff_added", output)

    def test_python_wdiff_fallback_strike(self):
        output, identical = wdiff_html.run_wdiff(
            str(self.old_file),
            str(self.new_file),
            [],
            color_mode="strike",
            python_wdiff="yes",
        )
        self.assertFalse(identical)
        self.assertIn("<strike>", output)
        self.assertIn("</strike>", output)
        self.assertIn("<b>", output)
        self.assertIn("</b>", output)




@unittest.skipUnless(shutil.which('wdiff'), 'the program `wdiff` is not installed')
class TestReview2026(unittest.TestCase):
    """Problems found in the 2026 review (see BUGS26.md)."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.a = os.path.join(self.tmpdir, 'a.txt')
        self.b = os.path.join(self.tmpdir, 'b.txt')
        with open(self.a, 'w', encoding='utf-8') as f:
            f.write('caff\u00e8 uno due\n')
        with open(self.b, 'w', encoding='utf-8') as f:
            f.write('caff\u00e8 uno tre\n')

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_wdiff_error_returns_status(self):
        """a failure of wdiff gives ('error', message), not False (ColDoc unpacks it)"""
        args = types.SimpleNamespace(python_wdiff='no')
        with contextlib.redirect_stderr(open(os.devnull, 'w')):
            r = wdiff_html.process_file_pair_body(self.a, self.b, ['--no-such-option'], args)
        self.assertIsInstance(r, tuple)
        self.assertEqual(r[0], 'error')

    def test_wdiff_output_decoded_as_utf8(self):
        """the output of wdiff is UTF-8 also under LANG=C"""
        import subprocess
        env = dict(os.environ, LC_ALL='C', PYTHONCOERCECLOCALE='0', PYTHONUTF8='0')
        code = ('import sys, types; sys.path.insert(0, sys.argv[1]); import wdiff_html as W; '
                'r = W.process_file_pair_body(sys.argv[2], sys.argv[3], [], '
                'types.SimpleNamespace(python_wdiff="no")); print(r[0]); print(ascii(r[1]))')
        p = subprocess.run([sys.executable, '-c', code,
                            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            self.a, self.b], env=env, capture_output=True, text=True, errors='replace')
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        status, body = p.stdout.split('\n')[:2]
        self.assertEqual(status, 'diff', body)
        self.assertIn('caff\\xe8', body)


@unittest.skipUnless(wdiff_html.git is not None and shutil.which('git'), 'needs GitPython and git')
class TestGitMode(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tmpdir.name)
        self.old_cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmpdir.cleanup()

    def test_symlink_is_not_followed(self):
        """--git: a symlink in the repository is compared as its target, not followed (D5)"""
        import subprocess
        secret = self.base / 'secret.txt'
        secret.write_text('TOPSECRET\n', encoding='utf-8')
        repo = self.base / 'repo'
        repo.mkdir()
        env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org',
                   GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.org')
        for env_var in ('GIT_DIR', 'GIT_INDEX_FILE', 'GIT_WORK_TREE'):
            env.pop(env_var, None)
        def g(*a):
            subprocess.run(['git', *a], cwd=repo, env=env, check=True, capture_output=True)
        g('init', '-q')
        (repo / 'a.txt').write_text('alpha beta\n', encoding='utf-8')
        g('add', 'a.txt')
        g('commit', '-q', '-m', 'one')
        os.symlink(str(secret), repo / 'link')
        (repo / 'a.txt').write_text('alpha gamma\n', encoding='utf-8')
        g('add', 'a.txt', 'link')
        g('commit', '-q', '-m', 'two')
        out = self.base / 'out'
        os.chdir(repo)
        with mock.patch.dict(os.environ, {k: v for k, v in env.items()}, clear=True):
            with contextlib.redirect_stdout(open(os.devnull, 'w')):
                self.assertTrue(wdiff_html.main(['--git', '-N', '--python-wdiff=yes', 'HEAD', '-o', str(out)]))
        pages = {p.name: p.read_text(encoding='utf-8') for p in out.rglob('*.html')}
        self.assertIn('a.txt.html', pages)
        for name, html in pages.items():
            self.assertNotIn('TOPSECRET', html, name)
        self.assertIn(str(secret), pages.get('link.html', ''))


if __name__ == "__main__":
    unittest.main()
