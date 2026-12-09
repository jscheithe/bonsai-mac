"""Hidden checks of index.html, styles.css and app.js (Python standard library only).

Each check prints "FAIL <name>: <why>" when it fails; the last line is
"page checks: N passed, M failed". Run in the working copy.
"""
import colorsys
import re
import sys
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CONTROLS = ("name", "email", "password", "confirm", "plot", "terms")


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []

    def walk(self):
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.walk()

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)

    def inside(self, tag):
        p = self.parent
        while p is not None:
            if p.tag == tag:
                return True
            p = p.parent
        return False


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        p = self.cur
        while p is not None and p.tag != tag:
            p = p.parent
        if p is not None and p.parent is not None:
            self.cur = p.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def page():
    b = Builder()
    b.feed(read("index.html"))
    return b.root


def by_tag(root, tag):
    return [n for n in root.walk() if n.tag == tag]


def by_id(root, ident):
    found = [n for n in root.walk() if n.attrs.get("id") == ident]
    return found[0] if len(found) == 1 else None


def norm(text):
    return re.sub(r"[^a-z]", "", (text or "").lower())


def root_colours(css):
    m = re.search(r":root\s*{([^}]*)}", css)
    out = {}
    for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m.group(1) if m else ""):
        out[name] = value.strip().lower()
    return out


def luminance(hexcolour):
    rgb = [int(hexcolour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hue_sat(hexcolour):
    r, g, b = (int(hexcolour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360, s


FAMILY = {   # hue range in degrees (wrapping) and minimum saturation; None: gray
    "--text": None, "--muted": None,
    "--error": ((340, 20), 0.35), "--link": ((190, 255), 0.3), "--button-bg": ((70, 165), 0.25),
}


def in_family(name, colour):
    hue, sat = hue_sat(colour)
    rule = FAMILY[name]
    if rule is None:
        return sat < 0.15
    (lo, hi), min_sat = rule
    inside = lo <= hue <= hi if lo < hi else (hue >= lo or hue <= hi)
    return inside and sat >= min_sat


CHECKS = []


def check(fn):
    CHECKS.append(fn)
    return fn


@check
def lang(root, css, js):
    html = by_tag(root, "html")
    assert html and html[0].attrs.get("lang") == "en", "<html> has no lang=\"en\""


@check
def image_alts(root, css, js):
    imgs = by_tag(root, "img")
    assert imgs, "no images left"
    for img in imgs:
        assert "alt" in img.attrs, "an img has no alt: %s" % img.attrs.get("src")
    logo = [i for i in imgs if "logo" in (i.attrs.get("src") or "")]
    divider = [i for i in imgs if "divider" in (i.attrs.get("src") or "")]
    assert logo and "riverside community garden" in logo[0].attrs.get("alt", "").lower(), "logo alt"
    assert divider and divider[0].attrs.get("alt") == "", "divider alt must be empty"


@check
def labels(root, css, js):
    controls = [n for n in root.walk() if n.tag == "select" or
                (n.tag == "input" and n.attrs.get("type", "text") not in ("submit", "button", "reset", "hidden"))]
    assert len(controls) >= 7, "form controls are missing"
    for c in controls:
        ident = c.attrs.get("id")
        found = [l for l in by_tag(root, "label") if l.attrs.get("for") == ident and l.text().strip()]
        assert ident and found, "no label for #%s" % ident


@check
def submit_button(root, css, js):
    buttons = [b for b in by_tag(root, "button") if b.inside("form")]
    assert len(buttons) == 1 and buttons[0].attrs.get("type") == "submit", "one <button type=submit> in the form"
    assert buttons[0].text().strip() == "Sign up", "button text"
    assert not [n for n in root.walk() if any(k.startswith("on") for k in n.attrs)], "on* attributes remain"


@check
def headings(root, css, js):
    levels = [int(n.tag[1]) for n in root.walk() if re.fullmatch(r"h[1-6]", n.tag)]
    assert levels.count(1) == 1 and levels[0] == 1, "exactly one h1, first: %s" % levels
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, "heading levels skip: %s" % levels


@check
def landmarks(root, css, js):
    for tag in ("header", "nav", "main", "footer"):
        assert len(by_tag(root, tag)) == 1, "one <%s>" % tag
    assert by_tag(root, "nav")[0].attrs.get("aria-label") == "Main", "nav aria-label"
    assert [f for f in by_tag(root, "form") if f.inside("main")], "the form is not inside <main>"


@check
def required_fields(root, css, js):
    for ident in CONTROLS:
        node = by_id(root, ident)
        assert node is not None and "required" in node.attrs, "#%s is not required" % ident


@check
def input_types_and_autocomplete(root, css, js):
    email = by_id(root, "email")
    assert email is not None and email.attrs.get("type") == "email", "email type"
    want = {"name": "name", "email": "email", "password": "new-password", "confirm": "new-password"}
    for ident, value in want.items():
        node = by_id(root, ident)
        assert node is not None and node.attrs.get("autocomplete") == value, "autocomplete of #%s" % ident


@check
def described_errors(root, css, js):
    for ident in CONTROLS:
        node = by_id(root, ident)
        want = "password-hint password-error" if ident == "password" else ident + "-error"
        got = " ".join((node.attrs.get("aria-describedby") or "").split()) if node is not None else ""
        assert node is not None and sorted(got.split()) == sorted(want.split()), \
            "#%s aria-describedby is %r" % (ident, got)
        for ref in want.split():
            assert by_id(root, ref) is not None, "#%s does not exist" % ref


@check
def live_regions(root, css, js):
    for ident in CONTROLS:
        node = by_id(root, ident + "-error")
        assert node is not None and node.attrs.get("aria-live") == "polite", "#%s-error aria-live" % ident
    status = by_id(root, "form-status")
    assert status is not None and status.attrs.get("role") == "status", "#form-status role"


@check
def link_texts(root, css, js):
    vague = {"clickhere", "here", "readmore", "more"}
    links = by_tag(root, "a")
    for a in links:
        assert norm(a.text()) not in vague, "vague link text: %r" % a.text().strip()
    texts = [a.text().strip().lower() for a in links]
    assert any("garden rules" in t for t in texts), "no link says garden rules"
    assert any("contact us" in t for t in texts), "no link says contact us"


@check
def focus_outline(root, css, js):
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert not re.search(r"outline\s*:\s*(none|0)\b", plain), "an outline is removed"
    rules = re.findall(r"([^{}]*:focus-visible[^{}]*){([^}]*)}", plain)
    assert any(re.search(r"outline\s*:\s*[^;]*\S", body) and not re.search(r"outline\s*:\s*(none|0)\b", body)
               for _, body in rules), "no :focus-visible rule with an outline"


@check
def text_contrast(root, css, js):
    colours = root_colours(css)
    assert colours.get("--bg") == "#ffffff", "--bg must stay #ffffff"
    for name in ("--text", "--muted", "--error", "--link"):
        value = colours.get(name, "")
        assert re.fullmatch(r"#[0-9a-f]{6}", value), "%s is not six-digit hex: %r" % (name, value)
        ratio = contrast(value, "#ffffff")
        assert ratio >= 4.5, "%s on --bg: %.2f" % (name, ratio)
        assert in_family(name, value), "%s %r left its colour family" % (name, value)


@check
def button_contrast(root, css, js):
    colours = root_colours(css)
    fg, bg = colours.get("--button-text", ""), colours.get("--button-bg", "")
    assert re.fullmatch(r"#[0-9a-f]{6}", fg) and re.fullmatch(r"#[0-9a-f]{6}", bg), "button colours"
    ratio = contrast(fg, bg)
    assert ratio >= 4.5, "--button-text on --button-bg: %.2f" % ratio
    assert in_family("--button-bg", bg), "--button-bg %r left its colour family" % bg


@check
def app_uses_validation(root, css, js):
    m = re.search(r"import\s*{([^}]*)}\s*from\s*[\"']\./validate\.js[\"']", js)
    names = {n.strip().split(" as ")[0] for n in m.group(1).split(",")} if m else set()
    assert {"validateSignup", "firstInvalidField"} <= names, "app.js imports %s" % sorted(names)
    assert "aria-invalid" in js and ".focus(" in js, "app.js does not set aria-invalid or focus"
    assert "Thanks! We'll be in touch." in js, "app.js success message"
    scripts = [s for s in by_tag(root, "script") if s.attrs.get("src") == "app.js"]
    assert scripts and scripts[0].attrs.get("type") == "module", "app.js is not loaded as a module"


def main():
    root, css, js = page(), read("styles.css"), read("app.js")
    failed = 0
    for fn in CHECKS:
        try:
            fn(root, css, js)
        except AssertionError as exc:
            failed += 1
            print("FAIL page %s: %s" % (fn.__name__, exc))
        except Exception as exc:          # a broken page is a failed check, not a crash
            failed += 1
            print("FAIL page %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("page checks: %d passed, %d failed" % (len(CHECKS) - failed, failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
