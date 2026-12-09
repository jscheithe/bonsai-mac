"""semver: Semantic Versioning 2.0.0 versions and npm-style version ranges.

See README.md for the rules this module follows.
"""
import re

__all__ = ["Version", "Range", "max_satisfying", "min_satisfying"]

_NUMERIC = re.compile(r"^(0|[1-9][0-9]*)$")
_IDENT = re.compile(r"^[0-9A-Za-z-]+$")
_CORE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
                   r"(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?$")


def _identifiers(text, what, numeric_rules):
    parts = text.split(".")
    out = []
    for part in parts:
        if not part or not _IDENT.match(part):
            raise ValueError("invalid %s: %r" % (what, text))
        if part.isdigit():
            if numeric_rules and not _NUMERIC.match(part):
                raise ValueError("leading zero in %s: %r" % (what, text))
            out.append(int(part) if numeric_rules else part)
        else:
            out.append(part)
    return tuple(out)


def _compare_identifiers(a, b):
    a_num, b_num = isinstance(a, int), isinstance(b, int)
    if a_num and b_num:
        return (a > b) - (a < b)
    if a_num != b_num:
        return -1 if a_num else 1           # numeric identifiers sort before alphanumeric ones
    return (a > b) - (a < b)


class Version:
    """major.minor.patch, an optional prerelease and optional build metadata."""

    def __init__(self, major, minor, patch, prerelease=(), build=()):
        for n in (major, minor, patch):
            if not isinstance(n, int) or isinstance(n, bool) or n < 0:
                raise ValueError("version numbers are integers >= 0")
        self.major, self.minor, self.patch = major, minor, patch
        self.prerelease = tuple(prerelease)
        self.build = tuple(build)

    @classmethod
    def parse(cls, text):
        if not isinstance(text, str):
            raise ValueError("not a version: %r" % (text,))
        s = text.strip()
        if s.startswith("v"):
            s = s[1:]
        m = _CORE.match(s)
        if not m:
            raise ValueError("invalid version: %r" % (text,))
        pre = _identifiers(m.group(4), "prerelease", True) if m.group(4) is not None else ()
        build = _identifiers(m.group(5), "build", False) if m.group(5) is not None else ()
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)), pre, build)

    def __str__(self):
        s = "%d.%d.%d" % (self.major, self.minor, self.patch)
        if self.prerelease:
            s += "-" + ".".join(str(p) for p in self.prerelease)
        if self.build:
            s += "+" + ".".join(self.build)
        return s

    def __repr__(self):
        return "Version(%r)" % str(self)

    def compare(self, other):
        """-1, 0 or 1 by precedence; build metadata does not count."""
        a = (self.major, self.minor, self.patch)
        b = (other.major, other.minor, other.patch)
        if a != b:
            return -1 if a < b else 1
        if not self.prerelease or not other.prerelease:
            if self.prerelease:
                return -1
            if other.prerelease:
                return 1
            return 0
        for x, y in zip(self.prerelease, other.prerelease):
            c = _compare_identifiers(x, y)
            if c:
                return c
        n, m = len(self.prerelease), len(other.prerelease)
        return (n > m) - (n < m)

    def _other(self, other):
        if isinstance(other, str):
            try:
                return Version.parse(other)
            except ValueError:
                return None
        return other if isinstance(other, Version) else None

    def __eq__(self, other):
        other = self._other(other)
        return NotImplemented if other is None else self.compare(other) == 0

    def __lt__(self, other):
        other = self._other(other)
        return NotImplemented if other is None else self.compare(other) < 0

    def __le__(self, other):
        other = self._other(other)
        return NotImplemented if other is None else self.compare(other) <= 0

    def __gt__(self, other):
        other = self._other(other)
        return NotImplemented if other is None else self.compare(other) > 0

    def __ge__(self, other):
        other = self._other(other)
        return NotImplemented if other is None else self.compare(other) >= 0

    def __hash__(self):
        return hash((self.major, self.minor, self.patch, self.prerelease))

    def bump(self, part):
        """A new Version with one part raised; prerelease and build are dropped unless noted."""
        if part == "major":
            if self.prerelease and self.minor == 0 and self.patch == 0:
                return Version(self.major, 0, 0)
            return Version(self.major + 1, 0, 0)
        if part == "minor":
            if self.prerelease and self.patch == 0:
                return Version(self.major, self.minor, 0)
            return Version(self.major, self.minor + 1, 0)
        if part == "patch":
            if self.prerelease:
                return Version(self.major, self.minor, self.patch)
            return Version(self.major, self.minor, self.patch + 1)
        if part == "prerelease":
            if not self.prerelease:
                return Version(self.major, self.minor, self.patch + 1, (0,))
            pre = list(self.prerelease)
            if isinstance(pre[-1], int):
                pre[-1] += 1
            else:
                pre.append(0)
            return Version(self.major, self.minor, self.patch, pre)
        raise ValueError("unknown part: %r" % (part,))


# --- ranges -------------------------------------------------------------------

_OPS = (">=", "<=", ">", "<", "=")
_X = ("x", "X", "*")
_PARTIAL = re.compile(r"^v?(\*|x|X|0|[1-9][0-9]*)(?:\.(\*|x|X|0|[1-9][0-9]*)"
                      r"(?:\.(\*|x|X|0|[1-9][0-9]*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?)?)?$")


class _Partial:
    """A version with missing or wildcard parts: None for each of them."""

    def __init__(self, text):
        m = _PARTIAL.match(text)
        if not m:
            raise ValueError("invalid version in range: %r" % (text,))
        nums = [None if g is None or g in _X else int(g) for g in m.groups()[:3]]
        for i in range(1, 3):                      # nothing after a wildcard counts
            if nums[i - 1] is None:
                nums[i] = None
        self.major, self.minor, self.patch = nums
        self.prerelease = _identifiers(m.group(4), "prerelease", True) if m.group(4) and nums[2] is not None else ()

    def full(self):
        return self.patch is not None

    def floor(self):
        return Version(self.major or 0, self.minor or 0, self.patch or 0, self.prerelease)

    def next_up(self):
        """The first version above everything this partial matches (None for '*')."""
        if self.major is None:
            return None
        if self.minor is None:
            return Version(self.major + 1, 0, 0)
        return Version(self.major, self.minor + 1, 0)


class _Comparator:
    def __init__(self, op, version):
        self.op, self.version = op, version

    def test(self, v):
        c = v.compare(self.version)
        return {">=": c >= 0, "<=": c <= 0, ">": c > 0, "<": c < 0, "=": c == 0}[self.op]

    def __repr__(self):
        return "%s%s" % (self.op, self.version)


_ANY = [_Comparator(">=", Version(0, 0, 0))]
_NONE = [_Comparator("<", Version(0, 0, 0))]


def _primitive(op, p):
    if p.full():
        return [_Comparator(op or "=", p.floor())]
    up = p.next_up()
    if op in ("=", ""):
        return _ANY if up is None else [_Comparator(">=", p.floor()), _Comparator("<", up)]
    if op == ">=":
        return [_Comparator(">=", p.floor())]
    if op == "<":
        return _NONE if up is None else [_Comparator("<", p.floor())]
    if op == ">":
        return _NONE if up is None else [_Comparator(">=", up)]
    return _ANY if up is None else [_Comparator("<", up)]          # <=


def _tilde(p):
    if p.major is None:
        return _ANY
    if p.minor is None:
        return [_Comparator(">=", p.floor()), _Comparator("<", Version(p.major + 1, 0, 0))]
    return [_Comparator(">=", p.floor()), _Comparator("<", Version(p.major, p.minor + 1, 0))]


def _caret(p):
    if p.major is None:
        return _ANY
    low = _Comparator(">=", p.floor())
    if p.major > 0 or p.minor is None:
        return [low, _Comparator("<", Version(p.major + 1, 0, 0))]
    if p.minor > 0 or p.patch is None:
        return [low, _Comparator("<", Version(0, p.minor + 1, 0))]
    return [low, _Comparator("<", Version(0, 0, p.patch + 1))]


def _hyphen(a, b):
    low = _Comparator(">=", a.floor())
    if b.major is None:
        return [low]
    if b.full():
        return [low, _Comparator("<=", b.floor())]
    return [low, _Comparator("<", b.next_up())]


def _comparator_set(text):
    tokens = text.split()
    if not tokens:
        return list(_ANY)
    if len(tokens) == 3 and tokens[1] == "-":
        return _hyphen(_Partial(tokens[0]), _Partial(tokens[2]))
    out = []
    for token in tokens:
        if token == "-":
            raise ValueError("a hyphen range needs one version on each side")
        if token[0] == "~":
            out += _tilde(_Partial(token[1:]))
        elif token[0] == "^":
            out += _caret(_Partial(token[1:]))
        else:
            op = next((o for o in _OPS if token.startswith(o)), "")
            out += _primitive(op, _Partial(token[len(op):]))
    return out


class Range:
    """npm-style ranges: comparator sets joined by '||'; see README.md."""

    def __init__(self, text):
        if not isinstance(text, str):
            raise ValueError("not a range: %r" % (text,))
        self.text = text
        self.sets = [_comparator_set(part) for part in text.split("||")]

    def __repr__(self):
        return "Range(%r)" % self.text

    def contains(self, version):
        v = Version.parse(version) if isinstance(version, str) else version
        return any(self._set_contains(s, v) for s in self.sets)

    __contains__ = contains

    @staticmethod
    def _set_contains(comparators, v):
        if not all(c.test(v) for c in comparators):
            return False
        if not v.prerelease:
            return True
        # a prerelease only matches if a comparator names a prerelease of the same version
        return any(c.version.prerelease and (c.version.major, c.version.minor, c.version.patch)
                   == (v.major, v.minor, v.patch) for c in comparators)


def _satisfying(versions, range_, pick):
    r = range_ if isinstance(range_, Range) else Range(range_)
    found = None
    for item in versions:
        try:
            v = Version.parse(item) if isinstance(item, str) else item
        except ValueError:
            continue                                   # invalid versions are skipped
        if r.contains(v) and (found is None or pick(v, found)):
            found = v
    return found


def max_satisfying(versions, range_):
    """The highest version in versions that the range contains, or None."""
    return _satisfying(versions, range_, lambda v, best: v > best)


def min_satisfying(versions, range_):
    """The lowest version in versions that the range contains, or None."""
    return _satisfying(versions, range_, lambda v, best: v < best)
