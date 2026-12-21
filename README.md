# Frontier Arcana

Small HTML pages at [frontierarcana.com](https://frontierarcana.com), published
by pushing to a GitHub repository. Pages can ask Claude, and visitors need no
account.

## Publish a page

Tell a coding agent, in the page's repository:

> Read this and publish my page:
> https://raw.githubusercontent.com/chris-arsenault/frontier-arcana/main/INTEGRATION.md

[INTEGRATION.md](INTEGRATION.md) covers setup, updates, the landing page card,
asking Claude and fixing a failed publish.

The first repository to use a name keeps it. Request limits are in
[limits.rs](backend/src/limits.rs).

## Operate it

- **Let another account publish:** add it to `publishers` in
  [publish.tf](infrastructure/terraform/publish.tf) and deploy.
- **Remove a page:** remove its workflow file, then delete its folder:
  `aws s3 rm --recursive s3://frontier-arcana-frontend-559098897826/<folder>/`.
- **Deploy this repository:** push to `main`. Its deployer role is
  `project-frontier-arcana.tf` in `ahara-infra`.

## Contents

- `INTEGRATION.md`: the guide for agents working in page repositories.
- `site/`: shows the published BZedhub/Main-Town page as the landing page.
- `client/claude.js`: the browser side of `window.claude`.
- `client/footer.js`: the footer under every page, served as part of `claude.js`.
- `backend/`: the function that asks Claude, counts requests and lists pages.
- `publish/`: the script the publish workflow runs.
- `infrastructure/terraform/`: the site, function, guest identity pool and
  publish role.
