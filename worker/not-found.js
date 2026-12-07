// SPDX-License-Identifier: Apache-2.0 OR MIT

// Runs only for the paths listed in assets.run_worker_first in
// wrangler.jsonc: /404.html and the six pages the Jekyll site linked as
// /name.html. Everything else is a static asset.
//
// - /name.html answers with one 301 to the page's canonical /name/, so
//   old links and search results reach it without a redirect chain.
// - /404.html is served with a 404 status: static assets would serve it
//   with 200, which search engines report as a soft 404. Any other
//   missing path already gets it with 404 (not_found_handling).
const MOVED = new Set([
  "about",
  "cookies",
  "privacy",
  "terms",
  "training-plans",
  "workout-routines",
]);

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const name = url.pathname.match(/^\/([a-z-]+)\.html$/)?.[1];
    if (name && MOVED.has(name)) {
      return Response.redirect(new URL(`/${name}/${url.search}`, url), 301);
    }
    const page = await env.ASSETS.fetch(new URL("/404.html", url));
    return new Response(page.body, { status: 404, headers: page.headers });
  },
};
