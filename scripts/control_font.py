"""Writes web/src/control-font.ts: the font of the controls, Source Sans 3 in the weights 400 to 700
for the Latin letters, with its licence. Run it again only to take a newer version of the font:

    uv run --no-project python scripts/control_font.py
"""

import base64
import re
import urllib.request
from pathlib import Path

CSS = "https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400..700"
LICENCE = "https://raw.githubusercontent.com/google/fonts/main/ofl/sourcesans3/OFL.txt"
OUT = Path(__file__).parent.parent / "web/src/control-font.ts"
# Google serves woff2 files only to a browser that it knows.
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140.0.0.0"


def get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": BROWSER})
    return urllib.request.urlopen(request).read()


latin = get(CSS).decode().split("/* latin */")[1]
url = re.search(r"url\((\S+\.woff2)\)", latin).group(1)
characters = re.search(r"unicode-range: ([^;]+);", latin).group(1)
data = base64.b64encode(get(url)).decode()
licence = get(LICENCE).decode().strip()
assert "*/" not in licence and "`" not in licence and "$" not in licence and "\\" not in licence

OUT.write_text(f"""// Written by scripts/control_font.py. Do not edit it by hand.

/** The font of the controls, with its licence, which each copy of the font must hold. */
export const CONTROL_FONT_CSS = `/*
{licence}
*/
@font-face {{
  font-family: "mtp controls"; font-style: normal; font-weight: 400 700;
  src: url(data:font/woff2;base64,{data}) format("woff2");
  unicode-range: {characters};
}}
`;
""")
print(OUT, len(OUT.read_text()), "characters, from", url)
