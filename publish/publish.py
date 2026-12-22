"""Publishes one or more pages from the calling repository to frontierarcana.com.

Called by .github/workflows/publish-page.yml with AWS credentials in place:
    publish.py SOURCE_DIRECTORY OWNER/REPOSITORY BUCKET [--layout single|folders]
"""

import argparse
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


def describe(html, repository, name=None):
    """The app.json for a page. backend/src/apps.rs reads it."""
    head = Head()
    head.feed(html)
    name = name or repository.split("/")[1]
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


def build(source, site, repository, name=None):
    """Copies the public files of `source` to `site`, ready to upload."""
    if not (source / "index.html").is_file():
        if name is None:
            sys.exit("There is no index.html at the top of the repository.")
        sys.exit(f"There is no index.html in apps/{name}/.")
    shutil.copytree(source, site, ignore=shutil.ignore_patterns(".*", "*.md"))
    app = describe((site / "index.html").read_text("utf-8", "replace"), repository, name)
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
        sys.exit(f"frontierarcana.com/{app['path']}/ belongs to {owner}. Choose a different page name.")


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


def page_sources(source, repository, layout):
    if layout == "single":
        return [(source, None)]
    if repository.casefold() == HOME.casefold():
        sys.exit(f"{HOME} must publish its home page from the repository root.")

    apps = source / "apps"
    if not apps.is_dir():
        sys.exit("There are no page folders in apps/.")
    folders = sorted(
        folder for folder in apps.iterdir()
        if folder.is_dir() and not folder.name.startswith(".")
    )
    if not folders:
        sys.exit("There are no page folders in apps/.")
    for folder in folders:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", folder.name):
            sys.exit(f"Invalid page folder apps/{folder.name}/. Use lowercase letters, digits and hyphens.")
        if folder.name == "main-town":
            sys.exit(f"The main-town page belongs to {HOME}.")
    return [(folder, folder.name) for folder in folders]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("repository")
    parser.add_argument("bucket")
    parser.add_argument("--layout", choices=("single", "folders"), default="single")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as directory:
        pages = []
        for source, name in page_sources(args.source, args.repository, args.layout):
            site = Path(directory) / (name or "site")
            app = build(source, site, args.repository, name)
            check_folder_is_free(args.bucket, app)
            pages.append((site, app))
        for site, app in pages:
            upload(args.bucket, site, app)
            print(f"Published {app['name']} to https://frontierarcana.com/{app['path']}/")


if __name__ == "__main__":
    main()
