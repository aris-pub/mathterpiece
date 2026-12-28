"""Colors, which the compiler holds as CSS text in one form for each color. A channel is a real from 0
to 1 that is never rounded (Rule color-channel-values). A color with a dark value of its own is
light-dark(L, D)."""

import re
from fractions import Fraction

# The CSS named colors.
CSS_COLORS: dict[str, str] = {
    "aliceblue": "f0f8ff",
    "antiquewhite": "faebd7",
    "aqua": "00ffff",
    "aquamarine": "7fffd4",
    "azure": "f0ffff",
    "beige": "f5f5dc",
    "bisque": "ffe4c4",
    "black": "000000",
    "blanchedalmond": "ffebcd",
    "blue": "0000ff",
    "blueviolet": "8a2be2",
    "brown": "a52a2a",
    "burlywood": "deb887",
    "cadetblue": "5f9ea0",
    "chartreuse": "7fff00",
    "chocolate": "d2691e",
    "coral": "ff7f50",
    "cornflowerblue": "6495ed",
    "cornsilk": "fff8dc",
    "crimson": "dc143c",
    "cyan": "00ffff",
    "darkblue": "00008b",
    "darkcyan": "008b8b",
    "darkgoldenrod": "b8860b",
    "darkgray": "a9a9a9",
    "darkgreen": "006400",
    "darkgrey": "a9a9a9",
    "darkkhaki": "bdb76b",
    "darkmagenta": "8b008b",
    "darkolivegreen": "556b2f",
    "darkorange": "ff8c00",
    "darkorchid": "9932cc",
    "darkred": "8b0000",
    "darksalmon": "e9967a",
    "darkseagreen": "8fbc8f",
    "darkslateblue": "483d8b",
    "darkslategray": "2f4f4f",
    "darkslategrey": "2f4f4f",
    "darkturquoise": "00ced1",
    "darkviolet": "9400d3",
    "deeppink": "ff1493",
    "deepskyblue": "00bfff",
    "dimgray": "696969",
    "dimgrey": "696969",
    "dodgerblue": "1e90ff",
    "firebrick": "b22222",
    "floralwhite": "fffaf0",
    "forestgreen": "228b22",
    "fuchsia": "ff00ff",
    "gainsboro": "dcdcdc",
    "ghostwhite": "f8f8ff",
    "gold": "ffd700",
    "goldenrod": "daa520",
    "gray": "808080",
    "green": "008000",
    "greenyellow": "adff2f",
    "grey": "808080",
    "honeydew": "f0fff0",
    "hotpink": "ff69b4",
    "indianred": "cd5c5c",
    "indigo": "4b0082",
    "ivory": "fffff0",
    "khaki": "f0e68c",
    "lavender": "e6e6fa",
    "lavenderblush": "fff0f5",
    "lawngreen": "7cfc00",
    "lemonchiffon": "fffacd",
    "lightblue": "add8e6",
    "lightcoral": "f08080",
    "lightcyan": "e0ffff",
    "lightgoldenrodyellow": "fafad2",
    "lightgray": "d3d3d3",
    "lightgreen": "90ee90",
    "lightgrey": "d3d3d3",
    "lightpink": "ffb6c1",
    "lightsalmon": "ffa07a",
    "lightseagreen": "20b2aa",
    "lightskyblue": "87cefa",
    "lightslategray": "778899",
    "lightslategrey": "778899",
    "lightsteelblue": "b0c4de",
    "lightyellow": "ffffe0",
    "lime": "00ff00",
    "limegreen": "32cd32",
    "linen": "faf0e6",
    "magenta": "ff00ff",
    "maroon": "800000",
    "mediumaquamarine": "66cdaa",
    "mediumblue": "0000cd",
    "mediumorchid": "ba55d3",
    "mediumpurple": "9370db",
    "mediumseagreen": "3cb371",
    "mediumslateblue": "7b68ee",
    "mediumspringgreen": "00fa9a",
    "mediumturquoise": "48d1cc",
    "mediumvioletred": "c71585",
    "midnightblue": "191970",
    "mintcream": "f5fffa",
    "mistyrose": "ffe4e1",
    "moccasin": "ffe4b5",
    "navajowhite": "ffdead",
    "navy": "000080",
    "oldlace": "fdf5e6",
    "olive": "808000",
    "olivedrab": "6b8e23",
    "orange": "ffa500",
    "orangered": "ff4500",
    "orchid": "da70d6",
    "palegoldenrod": "eee8aa",
    "palegreen": "98fb98",
    "paleturquoise": "afeeee",
    "palevioletred": "db7093",
    "papayawhip": "ffefd5",
    "peachpuff": "ffdab9",
    "peru": "cd853f",
    "pink": "ffc0cb",
    "plum": "dda0dd",
    "powderblue": "b0e0e6",
    "purple": "800080",
    "rebeccapurple": "663399",
    "red": "ff0000",
    "rosybrown": "bc8f8f",
    "royalblue": "4169e1",
    "saddlebrown": "8b4513",
    "salmon": "fa8072",
    "sandybrown": "f4a460",
    "seagreen": "2e8b57",
    "seashell": "fff5ee",
    "sienna": "a0522d",
    "silver": "c0c0c0",
    "skyblue": "87ceeb",
    "slateblue": "6a5acd",
    "slategray": "708090",
    "slategrey": "708090",
    "snow": "fffafa",
    "springgreen": "00ff7f",
    "steelblue": "4682b4",
    "tan": "d2b48c",
    "teal": "008080",
    "thistle": "d8bfd8",
    "tomato": "ff6347",
    "turquoise": "40e0d0",
    "violet": "ee82ee",
    "wheat": "f5deb3",
    "white": "ffffff",
    "whitesmoke": "f5f5f5",
    "yellow": "ffff00",
    "yellowgreen": "9acd32",
}

HEX_RE = re.compile(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})")
HEX_TEXT_RE = re.compile(r"#?([0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")


def color_of(text: str) -> str | None:
    """The color that a string names, as #rrggbbaa: a CSS color name, transparent, or 3, 4, 6 or
    8 hex digits, with or without #, in either case. None for any other text (Rule
    color-literals)."""
    if m := HEX_TEXT_RE.fullmatch(text):
        return parse_color(f"#{m[1]}")
    # parse_color would also take a name with spaces around it, or with a # before it.
    if text.isascii() and text.isalpha():
        return parse_color(text)
    return None


def parse_color(text: str) -> str | None:
    """A hex color or a CSS color name, as #rrggbbaa; None if it is not one."""
    s = text.strip().lower()
    if s == "transparent":
        return "#00000000"
    if s in CSS_COLORS:
        return f"#{CSS_COLORS[s]}ff"
    m = HEX_RE.fullmatch(s)
    if not m:
        return None
    digits = m.group(1)
    if len(digits) in (3, 4):
        digits = "".join(d * 2 for d in digits)
    return f"#{digits}" if len(digits) == 8 else f"#{digits}ff"


LIGHT_DARK = "light-dark("
# The start of a color with a channel that is not k / 255.
REAL = "color(srgb "


def light(color: str) -> str:
    """A color's value on a light page."""
    return color[len(LIGHT_DARK) : color.index(",")] if color.startswith(LIGHT_DARK) else color


def dark(color: str) -> str:
    """A color's value on a dark page."""
    return color[color.index(",") + 2 : -1] if color.startswith(LIGHT_DARK) else color


def light_dark(a: str, b: str) -> str:
    """a on a light page and b on a dark one; one color when the two are the same, so two equal
    colors are always written alike."""
    la, db = light(a), dark(b)
    return la if la == db else f"{LIGHT_DARK}{la}, {db})"


def same(a: object, b: object) -> bool:
    """Equality of colors: two strings that both name colors are equal if the colors are."""
    if isinstance(a, str) and isinstance(b, str) and a != b:
        ca, cb = parse_color(a), parse_color(b)
        if ca is not None and cb is not None:
            return ca == cb
    return a == b


def channels(color: str) -> list[float]:
    """The channels r, g, b and a of a color with one value, each a real from 0 to 1 (Rule
    color-channel-values)."""
    if color.startswith(REAL):
        return [float(c) for c in color[len(REAL) : -1].replace(" /", "").split()]
    rgba = "#00000000" if color == "none" else parse_color(color)
    if rgba is None:
        raise ValueError(f"{color!r} is not a color")
    return [int(rgba[k : k + 2], 16) / 255 for k in (1, 3, 5, 7)]


def from_channels(written: list) -> str:
    """The color with the channels given, each brought into the range from 0 to 1. A color whose
    channels are all k / 255 is #rrggbbaa, and every other one color(srgb r g b / a), so that equal
    colors are always written alike."""
    cs = [min(max(float(c), 0.0), 1.0) + 0.0 for c in written]
    steps = [round(c * 255) for c in cs]
    if all(k / 255 == c for k, c in zip(steps, cs, strict=True)):
        return "#" + "".join(f"{k:02x}" for k in steps)
    r, g, b, a = (repr(c).removesuffix(".0") for c in cs)
    return f"{REAL}{r} {g} {b} / {a})"


def is_color(text: str) -> bool:
    """Whether a text is a color as the compiler holds one."""
    return text.startswith((LIGHT_DARK, REAL)) or re.fullmatch("#[0-9a-f]{8}", text) is not None


def mix(a: str, b: str, t: float) -> str:
    """t of the way from a to b, as CSS's color-mix(in srgb, a, b t*100%) computes it: with
    premultiplied alpha, so a transparent color takes on the other's hue. 'none' is transparent.
    Each mode is mixed on its own."""
    if not 0 <= t <= 1:
        raise ValueError("the amount must be between 0 and 1")
    if a.startswith(LIGHT_DARK) or b.startswith(LIGHT_DARK):
        return light_dark(_mix(light(a), light(b), t), _mix(dark(a), dark(b), t))
    return _mix(a, b, t)


def _mix(a: str, b: str, t: float) -> str:
    if a == b:
        return a
    # Worked out exactly, so that each channel is rounded once.
    ca, cb = ([Fraction(c) for c in channels(x)] for x in (a, b))
    t = Fraction(t)
    wa, wb = ca[3] * (1 - t), cb[3] * t
    alpha = wa + wb
    if alpha == 0:
        return "#00000000"
    rgb = [(x * wa + y * wb) / alpha for x, y in zip(ca[:3], cb[:3], strict=True)]
    return from_channels([*rgb, alpha])
