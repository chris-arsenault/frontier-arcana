"""Publishes the repository in ./app to its folder on frontierarcana.com.

Called by .github/workflows/publish-page.yml with AWS credentials in place:
    publish.py SOURCE_DIRECTORY OWNER/REPOSITORY BUCKET
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SCRIPT = b'<script src="/claude.js"></script>'
# The repository whose page is also the site's home page.
HOME = "BZedhub/Main-Town"
NO_CACHE = ["--cache-control", "no-cache"]


class Head(HTMLParser):
    """Collects the page's first <title> and its <meta> tags."""

    def __init__(self):
        super().__init__()
        self.title = None
        self.meta = {}
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title" and self.title is None:
            self._in_title = True
            self.title = ""
        elif tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            if key and attrs.get("content"):
                self.meta.setdefault(key.lower(), attrs["content"].strip())

    def handle_data(self, data):
        if self._in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


def describe(html, repository):
    """The app.json for a page. backend/src/apps.rs reads it."""
    head = Head()
    head.feed(html)
    name = repository.split("/")[1]
    return {
        "path": name.lower(),
        "name": (head.title or "").strip() or name,
        "description": head.meta.get("description") or head.meta.get("claude:search"),
        "image": head.meta.get("og:image"),
        "repository": repository,
        "published": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def add_script(html):
    """Puts claude.js first in <head>, or after the doctype if there is no <head>."""
    for tag in (rb"<head\b[^>]*>", rb"<html\b[^>]*>", rb"<!doctype[^>]*>"):
        match = re.search(tag, html, re.IGNORECASE)
        if match:
            return html[: match.end()] + SCRIPT + html[match.end() :]
    return SCRIPT + html


def at_root(html, path):
    """The home page as served from "/", with its relative files still in its folder."""
    return html.replace(SCRIPT, b'<base href="/%s/">' % path.encode() + SCRIPT, 1)


def build(source, site, repository):
    """Copies the public files of `source` to `site`, ready to upload."""
    if not (source / "index.html").is_file():
        sys.exit("There is no index.html at the top of the repository.")
    shutil.copytree(source, site, ignore=shutil.ignore_patterns(".*", "*.md"))
    app = describe((site / "index.html").read_text("utf-8", "replace"), repository)
    for page in [*site.rglob("*.html"), *site.rglob("*.htm")]:
        page.write_bytes(add_script(page.read_bytes()))
    (site / "app.json").write_text(json.dumps(app))
    return app


def check_folder_is_free(bucket, app):
    """Stops when another repository already publishes to this folder."""
    command = ["aws", "s3", "cp", f"s3://{bucket}/{app['path']}/app.json", "-"]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        if "(404)" in result.stderr:
            return
        sys.exit(result.stderr)
    owner = json.loads(result.stdout)["repository"]
    if owner != app["repository"]:
        sys.exit(f"frontierarcana.com/{app['path']}/ belongs to {owner}. Rename this repository to publish it.")


def put_page(bucket, key, page):
    subprocess.run(
        ["aws", "s3api", "put-object", "--bucket", bucket, "--key", key,
         "--body", page, "--content-type", "text/html", *NO_CACHE],
        check=True, stdout=subprocess.DEVNULL,
    )  # fmt: skip


def upload(bucket, site, app):
    # S3 has no directory index, so the page is also stored under the folder's
    # own address, "<path>/". The empty --exclude keeps sync from deleting it.
    target = f"s3://{bucket}/{app['path']}/"
    subprocess.run(
        ["aws", "s3", "sync", site, target, "--delete", "--exclude", "", "--no-progress", *NO_CACHE],
        check=True,
    )
    put_page(bucket, f"{app['path']}/", site / "index.html")
    if app["repository"] == HOME:
        home = site.parent / "home.html"
        home.write_bytes(at_root((site / "index.html").read_bytes(), app["path"]))
        put_page(bucket, "index.html", home)


def main():
    source, repository, bucket = sys.argv[1:]
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory) / "site"
        app = build(Path(source), site, repository)
        check_folder_is_free(bucket, app)
        upload(bucket, site, app)
    print(f"Published {app['name']} to https://frontierarcana.com/{app['path']}/")


if __name__ == "__main__":
    main()
