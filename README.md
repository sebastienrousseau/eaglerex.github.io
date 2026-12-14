# eaglerex.com
[![Codacy Badge](https://api.codacy.com/project/badge/Grade/73cd52c77f4841cb9becf5c77dbd6e7f)](https://app.codacy.com/gh/sebastienrousseau/eaglerex.com?utm_source=github.com&utm_medium=referral&utm_content=sebastienrousseau/eaglerex.com&utm_campaign=Badge_Grade_Settings)
[![FOSSA Status](https://app.fossa.com/api/projects/git%2Bgithub.com%2Fsebastienrousseau%2Feaglerex.com.svg?type=shield)](https://app.fossa.com/projects/git%2Bgithub.com%2Fsebastienrousseau%2Feaglerex.com?ref=badge_shield)

The Eagle Rex Cycling Club

## Build

The site is built with [ssg](https://static-site-generator.com/) 0.0.77
from the layouts of `themes/eaglerex` in
[ssg-themes.github.io](https://github.com/sebastienrousseau/ssg-themes.github.io).

```sh
make build       # build into site/ and run every check
make serve       # build, then serve on http://127.0.0.1:8000
make theme-sync THEME_DIR=../ssg-themes.github.io/themes/eaglerex
```

`content/` holds the pages, `static/` the images, icons and video, and
`worker/` the Cloudflare Workers configuration that serves `site/`.

## License
[![FOSSA Status](https://app.fossa.com/api/projects/git%2Bgithub.com%2Fsebastienrousseau%2Feaglerex.com.svg?type=large)](https://app.fossa.com/projects/git%2Bgithub.com%2Fsebastienrousseau%2Feaglerex.com?ref=badge_large)