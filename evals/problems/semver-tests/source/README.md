# semver

Semantic Versioning 2.0.0 versions and npm-style ranges, in one module
(`semver.py`), Python 3.9 or later, standard library only.

```python
from semver import Version, Range, max_satisfying

Version.parse("1.4.0-beta.2") < Version.parse("1.4.0")          # True
"1.4.2" in Range("^1.2.0 || >=3.0.0")                            # True
max_satisfying(["1.2.0", "1.4.9", "2.0.0"], "~1.4")              # Version('1.4.9')
```

## Versions

`Version.parse(text)` reads `MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`.
Spaces around the text and one leading lowercase `v` are ignored. The three
numbers are decimal integers without leading zeros (`0` itself is fine).
PRERELEASE and BUILD are dot-separated identifiers of ASCII letters, digits
and hyphens; no identifier may be empty. A purely numeric prerelease
identifier must not have a leading zero; build identifiers may. Anything
else raises `ValueError`, and so does a text that is not a `str`.

`Version(major, minor, patch, prerelease=(), build=())` builds one directly;
the three numbers must be ints >= 0 (not bools), else `ValueError`. The
attributes have the same names. In a parsed version, numeric prerelease
identifiers are ints and the others strings: `Version.parse("1.0.0-rc.1")
.prerelease == ("rc", 1)`. Build identifiers are always strings.

`str(v)` writes the version back in the same form (no `v`).

Precedence (`<`, `<=`, `>`, `>=`, `==`, and `v.compare(other)`, which
returns -1, 0 or 1):
1. major, then minor, then patch, numerically;
2. with equal numbers, a version with a prerelease is lower than one without;
3. two prereleases compare identifier by identifier from the left: numeric
   identifiers numerically, others in ASCII order, and a numeric identifier
   is lower than a non-numeric one; if all compared identifiers are equal,
   the one with fewer identifiers is lower;
4. build metadata never counts: `1.0.0+a == 1.0.0+b`, and they hash alike.

`1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta < 1.0.0-beta.2
< 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0`.

A version also compares with a string that parses as a version; `==` with
any other object, or a string that doesn't parse, is False.

`v.bump(part)` returns a new version; the build is always dropped:
- `"major"`: the next major version, x.0.0. A prerelease of x.0.0 itself
  becomes x.0.0 (`1.0.0-rc.1` -> `1.0.0`, but `1.2.0-rc.1` -> `2.0.0`).
- `"minor"`: x.(y+1).0; a prerelease of x.y.0 becomes x.y.0.
- `"patch"`: x.y.(z+1); a prerelease of x.y.z becomes x.y.z.
- `"prerelease"`: without a prerelease, x.y.(z+1)-0; with one, the last
  identifier goes up by one if it is numeric, else `.0` is appended
  (`1.2.3-alpha` -> `1.2.3-alpha.0`, `1.2.3-alpha.7` -> `1.2.3-alpha.8`).
- anything else raises `ValueError`.

## Ranges

`Range(text)` parses an npm-style range; `version in r` and
`r.contains(version)` take a `Version` or a version string (`ValueError` if
it doesn't parse).

A range is one or more *comparator sets* separated by `||`; a version is in
the range if it is in any set. A set is a list of comparators separated by
whitespace, and a version is in the set if it satisfies all of them. An
empty set (or an empty range) matches every version.

Comparators:
- `=V`, `>V`, `>=V`, `<V`, `<=V`, and a bare `V` (same as `=V`); no space
  between the operator and the version.
- `V` may be *partial*: `1`, `1.2`, or with `x`, `X` or `*` for a part
  (`1.x`, `1.2.*`, `*`). A part after a wildcard is a wildcard too. A
  prerelease only counts on a version with all three parts.
  - `=1.2`, `1.2`, `1.2.x` mean `>=1.2.0 <1.3.0`; `1`, `1.x` mean
    `>=1.0.0 <2.0.0`; `*` (and `x`) mean any version.
  - `>1.2` means `>=1.3.0`, `>1` means `>=2.0.0`; `>=1.2` means `>=1.2.0`;
    `<1.2` means `<1.2.0`; `<=1.2` means `<1.3.0`, `<=1` means `<2.0.0`.
  - With `*`: `>=*` and `<=*` match everything, `>*` and `<*` nothing.
- `~V` (tilde): patch-level changes. `~1.2.3` is `>=1.2.3 <1.3.0`, `~1.2`
  is `>=1.2.0 <1.3.0`, `~1` is `>=1.0.0 <2.0.0`, `~*` any version.
- `^V` (caret): changes that keep the leftmost non-zero part.
  `^1.2.3` is `>=1.2.3 <2.0.0`, `^0.2.3` is `>=0.2.3 <0.3.0`, `^0.0.3` is
  `>=0.0.3 <0.0.4`, `^1.2` and `^1.x` are `>=1.2.0 <2.0.0` and
  `>=1.0.0 <2.0.0`, `^0.0` and `^0.0.x` are `>=0.0.0 <0.1.0`, `^0` and
  `^0.x` are `>=0.0.0 <1.0.0`, `^*` any version.
- `A - B` (hyphen range; spaces around the hyphen, and nothing else in that
  set): `>=A` with missing parts of A as 0, and `<=B` if B is complete;
  if B is partial, below the next version up instead: `1.2.3 - 2.3` is
  `>=1.2.3 <2.4.0`, `1.2.3 - 2` is `>=1.2.3 <3.0.0`; `A - *` has no upper
  bound.

Prereleases: a version with a prerelease is in a comparator set only if it
satisfies every comparator **and** one of the set's comparators has a
prerelease on the same major.minor.patch. So `>=1.2.3-alpha` contains
`1.2.3-beta` and `1.2.4` but not `1.2.4-alpha`, and `^1.2.0` contains no
prerelease at all.

Malformed ranges raise `ValueError`: an invalid version or partial, an
operator without a version, a stray `-`.

## Picking versions

`max_satisfying(versions, range)` and `min_satisfying(versions, range)` take
an iterable of `Version`s or strings and a `Range` or range string, and
return the highest (lowest) version in the range as a `Version`, or `None`.
Strings that are not valid versions are skipped. Of several equal versions
(differing only in build) the first one wins.
