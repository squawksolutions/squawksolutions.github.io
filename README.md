# Squawk Solutions GitHub Pages

This is a [public repo](https://github.com/squawksolutions/squawksolutions.github.io) to just enable [Github Pages](https://pages.github.com/), with a branch named `gh-pages`.

There are subfolders in here that is published to by other repo, e.g. `www.timerz`.

This repo must be `public` per Github, but the subfolder repos can remain as `private`.

A simple `git push` would publish the contents, but be careful to not destroy the contents of the subfolders. 

## Run it locally

There is nothing to install or build. From the root of this repo:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000/>. Refresh the page to see an edit, and press `Ctrl+C` in the terminal to stop the server. If port 8000 is taken, use another number in both places.

Check changes here before pushing, because a push to `gh-pages` goes live straight away.

## Domain

`squawksolutions.com` uses Cloudflare for DNS: the `www` record is a `CNAME` to `squawksolutions.github.io`. GitHub Pages serves the `gh-pages` branch under the custom domain named in the `CNAME` file. Sign in to GitHub as an owner of the `squawksolutions` organization to change the Pages settings.
