# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## About this file

- **What goes here:** what the site is, how it ships, its page structure, and rules for editing it that the files don't show, each with its reason.
- **What goes elsewhere:** what the repo is for, how to run it locally and how the domain reaches it in `README.md`; a fact about one file in a comment beside it; why a change was made in its commit message. The site is small enough that these two files hold everything, so there is no `docs/` folder.
- **This repo is public,** this file included: nothing private goes in it.
- **Before adding a line, name the rule it states,** and sharpen an existing rule rather than adding a neighbour.

## What this is

A plain static website for Squawk Solutions, LLC, served via GitHub Pages at `www.squawksolutions.com` (set by `CNAME`). It is a landing page that links out to the company's products. There is **no build step, no test suite, and no dependencies** — `package.json` is an empty stub. `.nojekyll` disables Jekyll so files are served as-is.

## Deployment

The `gh-pages` branch *is* production. A plain `git push` to `gh-pages` publishes the site immediately — there is no CI or build. Preview locally first, as `README.md` describes.

Commit only as `squawkstudio@users.noreply.github.com`, as this clone's git config is set: every commit's address is public here, and a real one would publish it.

## Critical: the `timerz/` subfolder is foreign

`timerz/` is a compiled build (Create React App output: hashed `static/js`, `static/css`, `asset-manifest.json`) that is **published into this repo by a separate, private repository**. Do not hand-edit, regenerate, or delete its contents — a careless push from this repo can wipe what the other repo deployed. Treat it as read-only here. The same caution applies to any future subfolder owned by another repo (this repo must stay public for Pages; subfolder repos can be private).

## `/desk-gifts/` is another repo's site

GitHub Pages serves the public repo `squawksolutions/desk-gifts` at `www.squawksolutions.com/desk-gifts/`. Never add a `desk-gifts/` folder here: two sites would claim one address. The landing page loads its two desk gift pictures from there by full address, so no copy is kept here and a local preview shows them. That section, `#gifts`, shows designs nobody has built yet, so it never says one is in stock.

## Page structure

The site is hand-written HTML/CSS/JS — edit the source files directly, there is nothing to compile:

- `index.html` — the landing page, grouped by what a visitor can do: use an app (`#products`, Family Map largest because it is the main product), hire us (`#advisory`), see what is in development, or read about our volunteering (`#community`). A product moves from In development to Our apps, and gets a link, once its site is open to the public, so the page never links to a dead one. The advisory section names no client and describes no engagement: that work is confidential.
- `video.js` — `onVideoClick(link)` / `onPopClick()` drive a fullscreen modal that plays the logo video (`images/squawk-diamond.mp4`) when the logo is clicked.
- `images/squawk-diamond.mp4` — that video: the logo's toucan says the company name. It is **generated, not hand-edited**: change `scripts/logo-video.py` (scene, motion and sound), then run `scripts/make-logo-video.sh` (needs Blender 5 and ffmpeg). The script makes everything in it from `images/squawky.png`. Before adding an outside model, template or recording, check that its license allows commercial use, because this is a company's site.
- `images/wordmark.svg` — the company name as the logo, drawn as outlines; the page's `h1`. Its k is an open toucan beak whose arms start in the letter colour: keep that, and never give the whole k its own colour, or the name misreads as another word. Use `wordmark-on-dark.svg` on a dark ground and `wordmark-one-colour.svg` for one-colour print; a change to one goes in all three. Set it with the toucan's beak towards it.
- `fonts/` — the wordmark's typeface, Plus Jakarta Sans Bold, for headings. Its `OFL.txt` must stay beside it: the licence requires that.
- `styles.css` — all styling, including `#video_pop` (the modal overlay); its colours are the variables at the top.
- `images/familymap-poster.webp` — a copy of Family Map's own sample poster, of a fictional family. Never replace it with a real family's map.
- Root also holds favicons / PWA manifest assets (`site.webmanifest`, `browserconfig.xml`, `*.png`, `favicon.ico`) referenced from `index.html`.

## Social share image

`images/og-banner.png` (the 1200×630 card referenced by the `og:image`/`twitter:image` tags) is **generated, not hand-edited**. Regenerate it with `scripts/make-banner.sh` (needs ImageMagick 7 and macOS's Avenir Next font) after changing the wording, colors, toucan or `wordmark.svg`, then commit the resulting PNG. Don't edit the PNG directly — your changes would be lost on the next run.
