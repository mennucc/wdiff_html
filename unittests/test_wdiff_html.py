#!/usr/bin/env python3

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# Add parent directory to path so we can import the script directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wdiff_html

wdiff_installed = wdiff_html.check_wdiff_installed()

class TestMockWdiffHtml(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        base = Path(self.tmpdir.name)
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

    @mock.patch("wdiff_html.run_wdiff")
    def test_process_file_pair_body_returns_diff(self, mock_run_wdiff):
        mock_run_wdiff.return_value = ('<span class="wdiff_deleted">gamma</span>', False)
        status, html_output = wdiff_html.process_file_pair_body(
            str(self.old_file),
            str(self.new_file),
            ["-i"],
            self.args,
            display_old="old",
            display_new="new",
        )
        self.assertEqual(status, "diff")
        self.assertIn("wdiff_deleted", html_output)
        self.assertIn("old", html_output)
        self.assertIn("new", html_output)

    @mock.patch("wdiff_html.run_wdiff")
    def test_process_file_pair_writes_html_file(self, mock_run_wdiff):
        mock_run_wdiff.return_value = ('<span class="wdiff_deleted">gamma</span>', False)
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
        self.assertIn("wdiff_deleted", content)
        self.assertIn("wdiff_toggle-btn", content)

    @mock.patch("wdiff_html.check_wdiff_installed", return_value=True)
    @mock.patch("wdiff_html.run_wdiff")
    def test_main_single_file_path(self, mock_run_wdiff, _):
        mock_run_wdiff.return_value = ("<span>diff</span>", False)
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
        mock_run_wdiff.assert_called_once()
        self.assertTrue(self.output_file.exists())

@unittest.skipIf(not wdiff_installed, '`wdiff` is not available')
class TestWdiffHtml(unittest.TestCase):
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

    def test_process_file_pair_body_returns_diff(self):
        status, html_output = wdiff_html.process_file_pair_body(
            str(self.old_file),
            str(self.new_file),
            ["-i"],
            self.args,
            display_old="old",
            display_new="new",
        )
        self.assertEqual(status, "diff")
        self.assertIn("wdiff_deleted", html_output)
        self.assertIn("old", html_output)
        self.assertIn("new", html_output)

    def test_process_file_pair_writes_html_file(self):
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
        self.assertIn("wdiff_deleted", content)
        self.assertIn("wdiff_toggle-btn", content)

    def test_main_single_file_path(self):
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


    def test_main_recursive_dirs(self):
        output_dir = self.base / "lorem_out"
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
            ]
        )
        self.assertTrue(ret)
        generated = output_dir / "lorem.txt.html"
        self.assertTrue(generated.exists())
        content = generated.read_text(encoding="utf-8")
        self.assertIn("wdiff_", content)



if __name__ == "__main__":
    unittest.main()
