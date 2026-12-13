"""Diff visible text of the judge pages across Render and Vercel.

Reports every difference. Exit 1 when any page differs. Does not print secrets.
"""

from __future__ import annotations

import argparse
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser

PATHS = ("/", "/r/hand-built", "/proof", "/compare", "/blocks")
RENDER = "https://proofline-55q3.onrender.com"
VERCEL = "https://proofline-gray-sigma.vercel.app"
_SPACE = re.compile(r"\s+")


_VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_SKIP = {"script", "style", "noscript", "template"}


class _Visible(HTMLParser):
    """Tag-stripped copy of the text a reader can actually see.

    ``<title>``, script/style bodies, and elements marked ``hidden`` are not
    rendered in the page body, so they do not take part in the comparison.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._hidden: list[bool] = []
        self.parts: list[str] = []

    def _is_hidden(self) -> bool:
        return any(self._hidden)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        hidden = tag in _SKIP or any(name == "hidden" for name, _ in attrs)
        if tag not in _VOID:
            self._hidden.append(hidden)

    def handle_endtag(self, tag: str) -> None:
        if tag not in _VOID and self._hidden:
            self._hidden.pop()

    def handle_data(self, data: str) -> None:
        if self._is_hidden():
            return
        text = data.strip()
        if text:
            self.parts.append(text)


def visible_text(html: str) -> str:
    """Tag-stripped, whitespace-collapsed copy of the page."""
    parser = _Visible()
    parser.feed(html)
    parser.close()
    return _SPACE.sub(" ", " ".join(parser.parts)).strip()


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "proofline-parity/1"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read().decode("utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", default=RENDER)
    parser.add_argument("--vercel", default=VERCEL)
    args = parser.parse_args(argv)
    diffs = 0
    for path in PATHS:
        left_url = args.render.rstrip("/") + path
        right_url = args.vercel.rstrip("/") + path
        try:
            left = visible_text(fetch(left_url))
            right = visible_text(fetch(right_url))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"FAIL {path}: {exc}")
            diffs += 1
            continue
        if left == right:
            print(f"OK   {path} ({len(left)} chars)")
            continue
        diffs += 1
        print(f"DIFF {path}")
        print(f"  render {len(left)} chars")
        print(f"  vercel {len(right)} chars")
        for line in _first_mismatch(left, right):
            print(f"  {line}")
    if diffs:
        print(f"{diffs} page(s) differ")
        return 1
    print("no differences")
    return 0


def _first_mismatch(left: str, right: str) -> list[str]:
    a = left.split()
    b = right.split()
    limit = min(len(a), len(b))
    for index in range(limit):
        if a[index] != b[index]:
            start = max(0, index - 8)
            end = min(limit, index + 8)
            return [
                f"at word {index + 1}",
                "render: " + " ".join(a[start:end]),
                "vercel: " + " ".join(b[start:end]),
            ]
    if len(a) != len(b):
        return [f"word count render={len(a)} vercel={len(b)}"]
    return ["texts differ"]


if __name__ == "__main__":
    raise SystemExit(main())
