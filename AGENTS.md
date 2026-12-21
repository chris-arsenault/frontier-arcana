# Repository Instructions

`frontier-arcana` hosts small HTML pages at frontierarcana.com and lets them ask
Claude. See [INTEGRATION.md](INTEGRATION.md) for how pages publish and what they
can call.

- Pages come from other repositories and have no lint, test or build step. Keep
  publishing to one workflow file and one push.
- Visitors have no accounts. Access control is the guest identity pool in
  `guests.tf` plus the limits in `backend/src/limits.rs`. Do not connect the
  site to Ahara sign-in.
- The site-wide daily limit, prompt size and reply length together cap the
  Bedrock bill. Consider all three when changing one.
- Page repositories get the `frontier-arcana-publish` role only. Do not give them
  a deployer role: those can read the whole account and edit DNS.
- This repository must stay public. Private page repositories call its workflow.
- `claude.js` follows the `sample` contract of Claude artifacts. Keep names,
  results and error codes the same so pages run in both places.
- The landing page is the live copy of `BZedhub/Main-Town`. `site/index.html` only
  loads it, so design changes belong in that repository.
- `footer.js` runs inside pages it knows nothing about. Keep it out of their
  layout and styles, and check it against full-screen and scroll-locked pages.
- `publish/publish.py` writes `app.json` and `backend/src/apps.rs` reads it.
  Change them together.
- Agents in page repositories read `INTEGRATION.md` by URL and see nothing else
  here. Keep it complete on its own, at the same address, and update it with any
  change to publishing, `claude.js` or the limits.
- Run `make ci` before committing.
