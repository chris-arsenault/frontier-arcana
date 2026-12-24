# Publish a page on frontierarcana.com

You are a coding agent, and someone gave you this link so that their page goes
live at `https://frontierarcana.com/<name>/`. Do all of the steps yourself. The
person you work for makes simple HTML pages and does not need to know how
publishing works.

After setup, every push to `main` replaces the live page. There are no accounts,
keys or settings to ask anyone for.

## Before you start

- The GitHub repository must belong to **BZedhub** or **chris-arsenault**. It can
  be private.
- `<name>` is the repository name in lowercase. `BZedhub/Tarot-Terminal` becomes
  `https://frontierarcana.com/tarot-terminal/`. Choose the name with care:
  renaming the repository later publishes a second copy and leaves the old one.
- **The page is public, even from a private repository.** Everything in the
  repository is published by default except Markdown files and names that start with a dot.
  Move anything private out first, and tell the person if you find any.

## Set it up

1. **Put the page at `index.html`** in the top folder of the repository. Rename
   the file if it is called something else.

2. **Create `.github/workflows/publish.yml`** with exactly this:

   ```yaml
   on: { push: { branches: [main] } }
   permissions: { id-token: write, contents: read }
   jobs:
     publish:
       uses: chris-arsenault/frontier-arcana/.github/workflows/publish-page.yml@main
   ```

3. **Make the page fit the site** using [Rules for pages](#rules-for-pages) and,
   if it asks Claude anything, [Ask Claude](#ask-claude).

4. **Leave a note for the next agent.** Add this to the repository's `CLAUDE.md`,
   creating the file if needed:

   ```markdown
   Every push to `main` publishes this page to https://frontierarcana.com/<name>/.
   Before changing it, read
   https://raw.githubusercontent.com/chris-arsenault/frontier-arcana/main/INTEGRATION.md
   ```

5. **Commit and push to `main`.** Only `main` publishes. If the branch has
   another name, run `git branch -M main` first. If there is no GitHub repository yet:

   ```bash
   git init -b main && git add -A && git commit -m "First version"
   gh repo create BZedhub/<name> --private --source . --push
   ```

   If GitHub refuses the push because of the `workflow` scope, ask the person to
   run `gh auth refresh -s workflow`, then push again.

6. **Check that it is live.** Wait for the run, then read the page's record:

   ```bash
   gh run list --workflow publish.yml --limit 1
   gh run watch <run id> --exit-status
   curl -s https://frontierarcana.com/<name>/app.json
   ```

   `published` should be the time of your push. If you get HTML instead of JSON,
   the page is not published: a missing address answers with the landing page and
   status 200.

7. **Give the person the link**, and say that pushing to `main` updates it.

If you cannot use git or GitHub from where you are, give the person the finished
files and tell them which path each one goes at.

## Update it

Change the files, commit, and push to `main`. The live page is replaced within a
minute or two. Files you delete from the repository disappear from the site.

## Publish an existing build

For a project with its own build, pass the finished static files to the publisher.
Keep the build in the project's existing workflow. Upload only the public output
directory as the last step of the build job. The example assumes a job named
`build` that produces `dist/index.html` and uses paths relative to the page.

```yaml
      - uses: actions/upload-artifact@v7
        with:
          name: site
          path: dist/
          if-no-files-found: error
```

Add this job under `jobs` in the same workflow. Only the publisher needs
permission to request an identity token.

```yaml
  publish:
    needs: build
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    permissions: { id-token: write, contents: read }
    uses: chris-arsenault/frontier-arcana/.github/workflows/publish-page.yml@main
    with:
      artifact: site
```

The publisher downloads the named artifact from this run into an empty directory.
It never checks out the caller's source in this mode. A missing artifact fails
the job. The same ownership, metadata and public-file rules apply. For multiple
pages, include `apps/<name>/index.html` inside the artifact and set `layout: folders`.
Omit `artifact` to use checked-in files as before.

## Keep several pages in one repository

Put each page in `apps/<name>/index.html` with its assets next to it. Use
lowercase letters, digits and hyphens for folder names. Each folder publishes
to `https://frontierarcana.com/<name>/` and gets its own card. Only these
folders are uploaded, and the same public-file rules apply inside each one.

Use the workflow from step 2, with this added under the `publish` job,
next to `uses`.

```yaml
    with:
      layout: folders
```

Every push to `main` republishes each folder. Removing or renaming a whole
page folder leaves its old URL published. To take it down, contact
chris-arsenault. Main-Town uses the repository-root layout.

## Rules for pages

- **Plain files only.** Nothing is built or installed when publishing. Write
  HTML, CSS and JavaScript that a browser runs as it is, and load libraries from
  a CDN. Do not add a build step, tests or linters unless the person asks.
- **Use relative paths:** `style.css`, not `/style.css`. The page lives in a
  folder.
- **Link to files by full name:** `about.html` or `rules/index.html`. Only the
  top `index.html` opens from a folder address.
- **Start every `localStorage` key with the page's name**, such as
  `tarot-terminal:deck`. All pages on the site share one storage area, so other
  pages can read and overwrite it. Keep nothing secret there.
- **There is no database or server code.** A page can remember things in the
  visitor's browser and ask Claude. If an idea needs more, tell the person it
  has to be arranged with chris-arsenault.
- **Never put a key or password in the page.** Everyone can read it.

The landing page at `https://frontierarcana.com/` lists every page. Its card comes
from `index.html`:

| Card | Source |
| ---- | ------ |
| Name | `<title>`, or the repository name |
| Description | `<meta name="description">`, or the `claude:search` tag of a Claude artifact |
| Image | `<meta property="og:image">`, if there is one. A relative path works. |

Every page also gets its own storefront there, so a picture is optional. Give each page a real title and a one-sentence description.

## The home page

`BZedhub/Main-Town` is the home page. Every push to its `main` replaces
`https://frontierarcana.com/` as well as `/main-town/`, including the title and
description that show when someone shares the link. Only that repository can do this.

At `/`, the page is served with `<base href="/main-town/">`, so relative paths
work in both places. Two things to know when changing it:

- A link to `#section` leaves `/` for `/main-town/#section`. Scroll with
  JavaScript instead.
- It also answers every address that doesn't exist, with status 200.

## Ask Claude

Publishing adds a script to every HTML file that provides `window.claude`, the
same way Claude artifacts have it. Do not add the script yourself. Visitors need
no account.

```js
const sample = await window.claude?.use("sample");
if (sample) {
  try {
    const { text } = await sample("Write a haiku about rain");
    show(text);
  } catch (error) {
    show(error.code === "rate_limited" ? "The spirits are resting. Try later." : "No answer came.");
  }
}
```

- **Conversations:** pass a list of turns instead of a string. Each is
  `{ role: "user" | "assistant", content: "text" }`, and the last must be the
  user's. There is no system prompt, so put instructions in the first user turn.
- **Data:** `await sample.json(prompt)` returns parsed JSON. Describe the shape
  you want in the prompt.
- **Waiting:** answers take a few seconds and arrive all at once. Show that
  something is happening. Pass `{ signal }` to make a request cancellable.
- **Errors:** a failed request rejects with `{ code, message }`. Expect
  `rate_limited`, `refused`, `prompt_too_large`, `invalid_json` and
  `upstream_error`.

What to design around:

- **Requests are limited:** 20 an hour for each visitor's network, and 500 a day
  for the whole site. Ask only when the visitor does something, never on page
  load or a timer. The page must still make sense without an answer.
- **The model is always Claude Haiku 5.5**, whatever the page asks for. A
  conversation can be up to 64 KiB.
- **Text only.** Images, tools and other artifact features are not available:
  `window.claude.use` returns `null` for anything but `"sample"`.
- **Claude answers only on the live site.** On your own computer `window.claude`
  is missing, so the code above skips it. To test the rest of the page, define a
  fake `window.claude` in the browser console, not in the page.

A page made as a Claude artifact with `window.claude.use("sample")` works
unchanged. Replace other ways of reaching Claude, such as
`window.claude.complete(...)` or requests to `api.anthropic.com`, with the code
above.

## If publishing fails

Read the log with `gh run view <run id> --log-failed`.

| Message | What to do |
| ------- | ---------- |
| `There is no index.html at the top of the repository.` | Move or rename the page. |
| `... belongs to <owner>/<repository>. Choose a different page name.` | Another repository uses the name. Rename the page folder or, for the repository-root layout, rename the repository. |
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | The push was not to `main`, or the repository belongs to another account. |
| `... is requesting 'id-token: write', but is only allowed 'id-token: none'` | The `permissions` line is missing from `publish.yml`. This one shows on the run's web page, not in the log. |

These need chris-arsenault: taking a page down, moving it to a new name, letting
another GitHub account publish, and anything still failing after the steps above.
Tell the person what to pass on, including the link to the failed run.
