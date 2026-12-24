import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from publish import add_script, at_root, describe, main


class PublishTest(unittest.TestCase):
    def test_reads_the_card_from_the_page(self):
        html = """<html><head><title> Moon &amp; Sun </title>
        <meta name="claude:search" content="From Claude"><meta property="og:image" content="moon.png">
        </head><body><svg><title>Icon</title></svg></body></html>"""
        app = describe(html, "BZedhub/Moon-Sun")
        self.assertEqual(
            (app["path"], app["name"], app["description"], app["image"]),
            ("moon-sun", "Moon & Sun", "From Claude", "moon.png"),
        )
        self.assertEqual(describe("<p>hi", "BZedhub/Moon")["name"], "Moon")

    def test_puts_the_script_before_the_page_code(self):
        script = b'<script src="/claude.js"></script>'
        self.assertEqual(
            add_script(b"<html><HEAD lang=en><script>1</script></HEAD><header>"),
            b"<html><HEAD lang=en>" + script + b"<script>1</script></HEAD><header>",
        )
        self.assertEqual(add_script(b"<!doctype html><p>hi"), b"<!doctype html>" + script + b"<p>hi")

    def test_home_page_finds_its_files_from_the_root(self):
        page = add_script(b"<head><link href=a.css></head>")
        self.assertEqual(
            at_root(page, "main-town"),
            b'<head><base href="/main-town/"><script src="/claude.js"></script><link href=a.css></head>',
        )

    def test_publishes_each_app_folder_with_the_real_repository_as_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("ru-ai", "moon"):
                page = root / "apps" / name
                page.mkdir(parents=True)
                (page / "index.html").write_text("<html><head></head></html>")

            published = {}

            def upload(bucket, site, app):
                published[app["path"]] = json.loads((site / "app.json").read_text())
                self.assertIn(b'<script src="/claude.js"></script>', (site / "index.html").read_bytes())

            argv = ["publish.py", directory, "chris-arsenault/websites", "bucket", "--layout", "folders"]
            with (
                patch("sys.argv", argv),
                patch("publish.check_folder_is_free") as check,
                patch("publish.upload", side_effect=upload),
                patch("builtins.print"),
            ):
                main()

        self.assertEqual(set(published), {"ru-ai", "moon"})
        self.assertEqual(published["ru-ai"]["name"], "ru-ai")
        self.assertEqual(published["ru-ai"]["repository"], "chris-arsenault/websites")
        self.assertEqual(check.call_count, 2)

    def test_built_site_keeps_nested_assets_and_card_under_caller_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "private.ts").write_text("source")
            site = root / "app"
            (site / "assets").mkdir(parents=True)
            (site / "assets" / "main-abc.js").write_text("start()")
            (site / "index.html").write_text(
                '<head><title>Game</title><meta property="og:image" content="./cover.webp">'
                '<script type="module" src="./assets/main-abc.js"></script></head>'
            )
            (site / "cover.webp").write_bytes(b"cover")

            def inspect(bucket, page, app):
                self.assertEqual(app["path"], "my-game")
                self.assertEqual(app["image"], "./cover.webp")
                self.assertEqual((page / "cover.webp").read_bytes(), b"cover")
                self.assertEqual((page / "assets/main-abc.js").read_text(), "start()")
                self.assertIn('src="./assets/main-abc.js"', (page / "index.html").read_text())
                self.assertFalse((page / "private.ts").exists())
                self.assertEqual(json.loads((page / "app.json").read_text()), app)

            argv = ["publish.py", str(site), "chris-arsenault/My-Game", "bucket"]
            with (
                patch("sys.argv", argv),
                patch("publish.check_folder_is_free") as check,
                patch("publish.upload", side_effect=inspect) as upload,
                patch("builtins.print"),
            ):
                main()
                upload.assert_called_once()
                check.assert_called_once_with("bucket", upload.call_args.args[2])

    def test_an_existing_bzedhub_caller_still_publishes_the_home_page(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "index.html").write_text("<head></head>")
            argv = ["publish.py", directory, "BZedhub/Main-Town", "bucket"]
            with (
                patch("sys.argv", argv),
                patch("publish.check_folder_is_free"),
                patch("publish.subprocess.run") as sync,
                patch("publish.put_page") as put,
                patch("builtins.print"),
            ):
                main()

        self.assertIn("s3://bucket/main-town/", sync.call_args.args[0])
        self.assertEqual([call.args[1] for call in put.call_args_list], ["main-town/", "index.html"])


if __name__ == "__main__":
    unittest.main()
