---
name: pup-html-extraction
description: "Extracts text, links, attributes and structured JSON from HTML on the command line with pup and CSS selectors. Use when the user wants to scrape or filter HTML in a shell pipeline, pipes curl output into pup, or when a pup selector returns nothing, too little, or escaped characters. Covers pup 0.4.0 selector syntax and where it silently differs from real CSS. Not for pages rendered by JavaScript, or for editing HTML."
license: MIT
metadata:
  source: "https://github.com/ericchiang/pup"
  ref: "v0.4.0"
  commit: "fb09a23cce6c8ed60ba9b85035e3e27adff96aa3"
  version: "0.4.0"
  generator: "skillveriq"
---

# pup 0.4.0

`pup` reads HTML from standard input or `-f FILE` and prints what matches: `pup [flags] 'selectors [display function]'`.

**Know this first:** pup looks like CSS but has its own small parser. A selector that it does not understand usually matches nothing, with exit code 0, rather than failing. Treat empty output as "check the selector", not as "the page has none".

## Set up

Run `pup --version`. If it is missing, use the system's package manager or a binary from https://github.com/ericchiang/pup/releases/latest. Ask before installing.

## Common jobs

```bash
printf '%s' '<h2 class="title"><a href="/news">News</a></h2>' > page.html
test "$(pup -f page.html -p 'h2.title a attr{href}')" = "/news"
pup -f page.html -n 'table.results tr'             # how many elements match?
pup -f page.html -p 'h2.title a attr{href}'        # one attribute per line
pup -f page.html -p 'h2.title a text{}'            # text, one line per text node
pup -f page.html -p 'h2.title a json{}' | jq -r '.[] | [.text, .href] | @tsv'
```

- Always add `-p` when extracting data. By default pup escapes HTML, so `?a=1&b=2` comes out as `?a=1&amp;b=2`, also inside `json{}`.
- For several fields per record use `json{}` and `jq`. Separate `text{}` and `attr{}` runs cannot be joined safely, because elements without a value print no line.
- `json{}` gives each element's attributes as keys, plus `tag`, `text` and `children`. `text` holds only the element's own text; text of nested elements is under `children`. It always prints an array. The README says that a single match prints an object; the code does not do that. Empty result: `[]`.
- `text{}` also prints nodes that hold only spaces. Clean up with `| sed '/^[[:space:]]*$/d'`.

## Where pup differs from CSS

| You write | What happens | Write instead |
| --- | --- | --- |
| `.a.b` | only `.a` is tested | filter twice in `jq`, or match the exact attribute: `[class="a b"]` |
| `ul>li` | read as a tag name; matches nothing | `ul > li`, with spaces |
| `h2 ~ p` | no sibling combinator; matches nothing | `h2 + p` for the next element only |
| `[href='x']` | the single quotes become part of the value | `[href="x"]`, with the whole selector in single quotes |
| `div:has(a)` | error: not a valid pseudo class | `div:parent-of(a)`, direct children only |
| `li:first-child:not(.x)` | error: one pseudo-class per element | split the work into two pup calls |
| `:nth-child(2n)` | error | `:nth-child(even)` |
| `:nth-child(3n+4)` | never matches: the offset must be smaller than the step | `:nth-child(3n+1)`, then drop the first |
| `attr{data-id2}` | only letters and hyphens are accepted; matches nothing | `json{}` and `jq` |

- **Nested matches are skipped.** After an element matches, pup does not look inside it for more. `div` returns the outermost `div` elements only.
- `:contains("text")` looks at the element's own text, not at text inside its children, and is case-sensitive.
- Separate alternatives with a comma: `'h1, h2 text{}'`. The display function comes last, once, and applies to all of them.

## Flags

| Flag | Effect |
| --- | --- |
| `-f FILE`, `--file FILE` | read a file; `--file=FILE` is rejected |
| `-p`, `--plain` | do not escape HTML |
| `-n`, `--number` | print the number of matches |
| `-i N`, `--indent N` | indentation, also for `json{}` |
| `-l N`, `--limit N` | limit the depth that is printed |
| `--charset NAME` | set the encoding when characters look wrong |

Errors go to standard error with exit code 2.

## When the result is empty

1. Look at the HTML that you saved, not at the browser's inspector. Content added by JavaScript is not there, and pup cannot run it.
2. Count with `-n`, starting from the first part of the selector and adding one part at a time.
3. Compare the failing part with the table above.
