# Sitemap Diff Checker

CLI tool that:
1. Fetches robots.txt for a target site.
2. Discovers sitemap URLs.
3. Fetches and parses sitemap(s).
4. Compares discovered sitemap URLs against prior or reference state.
5. Reports additions, removals, inconsistencies, and useful diagnostics.

Initial goal:
- Small, reliable CLI
- Clear human-readable output
- Machine-readable output later
- Good tests
- Minimal dependencies

## Implemented library slice

Pure parsers in `sitemap_diff_checker.parse` handle robots.txt declarations,
XML URL sets, and sitemap indexes. `discovery.discover_sitemaps(site_url)` fetches
the origin's `/robots.txt` and returns unique absolute HTTP/HTTPS sitemap
declarations in document order. Directive names are case-insensitive, comments
are ignored, and multiple declarations (including cross-origin URLs) are supported.
Robots text uses UTF-8 with BOM support and replacement of invalid bytes.

No declarations means an empty list. The MVP has no documented fallback policy,
so this increment does not guess `/sitemap.xml` or other paths. A missing or
unavailable robots.txt raises a fetch error; it is not treated as an empty file.
Invalid or unsupported declared URLs also raise an error, unless `ignore_invalid=True` is supplied, in which case rejected declarations are skipped and the remaining valid declarations are returned in source order, deduplicated; an all-invalid robots file yields an empty list.

`fetch.fetch_bytes(url)` downloads an individual HTTP/HTTPS resource for a parser
to consume. It supports gzip HTTP responses and gzip files identified by their
magic bytes, with or without a `.gz` suffix. It uses only the Python standard
library, follows urllib's bounded HTTP/HTTPS redirects, and rejects credentials
in URLs. HTTPS uses the standard library's default certificate verification.
Non-ASCII URLs must use IDNA hostnames and percent-encoded paths/queries.
Only successful 2xx responses are accepted. URL, HTTP, connection/timeout,
unsupported content encoding, invalid gzip, and size failures raise `FetchError`.

The default socket timeout is 10 seconds per blocking operation (not an overall
deadline). Downloads and decompressed content are each limited to 10 MiB;
discovery uses a 512 KiB robots limit. Callers may override `timeout` and
`max_bytes`. Limits are enforced while reading, independently of Content-Length.
HTTP access may use the standard library's environment proxy configuration.

```python
from sitemap_diff_checker.discovery import discover_sitemaps
from sitemap_diff_checker.fetch import fetch_bytes
from sitemap_diff_checker.parse import parse_urlset

sitemap_urls = discover_sitemaps("https://example.com")
# For a known URL-set sitemap (use parse_sitemap_index for a known index):
# page_urls = parse_urlset(fetch_bytes(sitemap_urls[0]))
```

`diff.diff_urls(previous, current)` compares two URL sets and returns a dict with
`"added"` and `"removed"` keys, each a lexicographically sorted list of distinct
strings. Inputs are compared literally: no normalization, whitespace stripping,
case folding, scheme folding, fetching, or validation is performed. Each input is
consumed as a one-shot iterable, so generators are supported, and duplicate inputs
are removed. Caller collections are not mutated.

```python
from sitemap_diff_checker.diff import diff_urls

previous = ["https://a/", "https://b/"]
current = ["https://b/", "https://c/"]
assert diff_urls(previous, current) == {"added": ["https://c/"], "removed": ["https://a/"]}
```

## Offline compare CLI

A second, fully offline command compares two local sitemap XML files:

```sh
python3 -B -m sitemap_diff_checker compare PREVIOUS.xml CURRENT.xml
```

Both inputs are read from local XML files as bytes and parsed with the existing
`parse.parse_urlset` logic; the two URL sets are then compared with the existing
`diff.diff_urls` logic. The command performs no network access, and the input
files are preserved unchanged.

On success the command prints an `Added (N)` section followed by the
lexicographically sorted distinct URLs that appear in CURRENT but not in PREVIOUS,
then a `Removed (N)` section followed by the lexicographically sorted distinct URLs
that appear in PREVIOUS but not in CURRENT. Each section ends with a trailing
newline, the command exits with exit 0, and stderr stays empty.

```
Added (2)
https://example.com/c
https://example.com/d
Removed (2)
https://example.com/a
https://example.com/z
```

`--help` (and `compare --help`) prints usage to stdout and exits 0. A missing,
unreadable, or malformed input on either side produces exit 2 with a single-line
diagnostic written to stderr, no traceback on stderr, and empty stdout. Both
inputs are read and parsed before any result is printed, so a bad input on either
side never prints a partial result.

Recursive traversal and snapshots remain unimplemented.

Run the tests without public internet access:

```sh
python3 -m unittest discover -v
```
