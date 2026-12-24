# Repository Instructions

`frontier-arcana` hosts small HTML pages at frontierarcana.com and lets them ask
Claude. See [INTEGRATION.md](INTEGRATION.md) for how pages publish and what they
can call.

## What Arcana means here

Think cantrips, specialist knowledge, and hidden lore. Arcana can be the
obscure rules, jargon, and mechanics that insiders know, whether they come
from tax law, a legacy codebase, or plumbing codes. It can also be occult
lore, elixirs, and esoteric practices in the spirit of Renaissance
alchemists pursuing nature's secrets.

Tarot is one subject on Frontier Arcana. Let each page's own subject
determine its visuals, language, and interactions. Use decks, divination,
and tarot imagery only where they belong to that subject.

## Publishing and platform

- Publish static files from the calling repository or its named build artifact.
  Keep builds and tests in the caller, separate from the publishing role.
  Preserve one workflow file and one push for simple HTML pages.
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
- The home page belongs to `BZedhub/Main-Town`. Each push there replaces the
  bucket's root `index.html`, so design changes belong in that repository.
  `site/index.html` is a stand-in: editing it puts it back until the next push.
- Add nothing visible to other people's pages.
- `publish/publish.py` writes `app.json` and `backend/src/apps.rs` reads it.
  Change them together.
- Agents in page repositories read `INTEGRATION.md` by URL and see nothing else
  here. Keep it complete on its own, at the same address, and update it with any
  change to publishing, `claude.js` or the limits.
- Run `make ci` before committing.
