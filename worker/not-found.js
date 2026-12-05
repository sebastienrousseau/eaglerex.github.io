// SPDX-License-Identifier: Apache-2.0 OR MIT

// Runs only for /404.html (assets.run_worker_first in wrangler.jsonc).
// Static assets serve 404.html for any missing path with a 404 status
// (not_found_handling), but would serve /404.html itself with a 200
// status, which search engines report as a soft 404.
export default {
  async fetch(request, env) {
    const page = await env.ASSETS.fetch(new URL("/404.html", request.url));
    return new Response(page.body, { status: 404, headers: page.headers });
  },
};
