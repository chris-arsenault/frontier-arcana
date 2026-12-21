import unittest

from publish import add_script, at_root, describe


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


if __name__ == "__main__":
    unittest.main()
