# Frontier Arcana

Small HTML pages at [frontierarcana.com](https://frontierarcana.com), published
by pushing to a GitHub repository. Pages can ask Claude, and visitors need no
account.

## Publish a page

1. Put `index.html` at the top of a repository owned by an account in
   `publishers` ([publish.tf](infrastructure/terraform/publish.tf)). The
   repository can be private.
2. Add `.github/workflows/publish.yml`:

   ```yaml
   on: { push: { branches: [main] } }
   permissions: { id-token: write, contents: read }
   jobs:
     publish:
       uses: chris-arsenault/frontier-arcana/.github/workflows/publish-page.yml@main
   ```

3. Push to `main`. The page is at
   `https://frontierarcana.com/<repository name in lowercase>/` and on the
   landing page.

Every push to `main` publishes again. Files deleted from the repository are
deleted from the site. Everything in the repository becomes public on the site
except Markdown files and names that start with a dot. Link to other files with
relative paths (`style.css`, not `/style.css`).

The landing page card comes from the page's HTML:

| Card | Source |
| ---- | ------ |
| Name | `<title>`, or the repository name |
| Description | `<meta name="description">`, or the `claude:search` tag of a Claude artifact |
| Image | `<meta property="og:image">`, if there is one |

The first repository to use a name keeps it. If another account publishes a
repository with the same name, its publish run fails and says so.

## Ask Claude from a page

Publishing adds [claude.js](client/claude.js) to every HTML file. It gives pages
the same `window.claude` as a Claude artifact, so a page built in Claude works
unchanged:

```js
const sample = await window.claude.use("sample");
const { text } = await sample("Write a haiku about rain");
```

`sample` takes a prompt or a list of `{ role, content }` turns, and
`sample.json` returns parsed JSON. `signal` and `onText` work; the text arrives
in one piece. Images, tools and the other artifact features (`db`, `room` and
so on) are not available: `use` returns `null` for them. The model is always
Claude Haiku 5.5, and a prompt can be up to 64 KiB.

Each network address gets 20 requests an hour, and the whole site gets 500 a
day. Past that, `sample` rejects with the code `rate_limited`, so a page should
still make sense without an answer. The numbers are in
[limits.rs](backend/src/limits.rs).

## Operate it

- **Let another account publish:** add it to `publishers` in
  [publish.tf](infrastructure/terraform/publish.tf) and deploy.
- **Remove a page:** remove its workflow file, then delete its folder:
  `aws s3 rm --recursive s3://frontier-arcana-frontend-559098897826/<folder>/`.
- **Deploy this repository:** push to `main`. Its deployer role is
  `project-frontier-arcana.tf` in `ahara-infra`.

## Contents

- `site/`: the landing page.
- `client/claude.js`: the browser side of `window.claude`.
- `backend/`: the function that asks Claude, counts requests and lists pages.
- `publish/`: the script the publish workflow runs.
- `infrastructure/terraform/`: the site, function, guest identity pool and
  publish role.
