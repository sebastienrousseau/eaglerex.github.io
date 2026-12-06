// SPDX-License-Identifier: Apache-2.0 OR MIT

// Runs only for / and /404.html (assets.run_worker_first in
// wrangler.jsonc). Pages are linked as /name.html, so html_handling is
// none, which does not map / to /index.html: serve it here. Static
// assets serve 404.html for any missing path with a 404 status
// (not_found_handling), but would serve /404.html itself with a 200
// status, which search engines report as a soft 404.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      return env.ASSETS.fetch(new URL("/index.html", url), request);
    }
    const page = await env.ASSETS.fetch(new URL("/404.html", url));
    return new Response(page.body, { status: 404, headers: page.headers });
  },
};
