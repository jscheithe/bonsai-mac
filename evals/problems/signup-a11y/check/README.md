# Hidden checks for signup-a11y

`run.sh` runs two checkers in the working copy and prints
`signup checks: N passed, M failed` (35) last:

- `check_page.py` (python3, standard library): parses index.html with
  `html.parser` into a small tree and checks the eleven accessibility points
  of the prompt (15 checks, one or two per point), plus app.js's imports, its
  success message, `aria-invalid` and `.focus(`. Contrast is computed with
  the WCAG 2 formula from the six-digit hex values in `:root`; a colour also
  has to stay in its family (gray, red, blue, green by hue and saturation),
  so "make everything black" does not pass.
- `check_validate.mjs` (Node 22+): imports the working copy's validate.js and
  runs 20 tests of isValidEmail, validateSignup and firstInvalidField. If
  validate.js does not load or lacks one of the three, all 20 fail.

app.js's behaviour in a browser is not tested (no DOM without dependencies);
only that it uses the validation as the prompt says.

Validated (`bonsai eval check signup-a11y`; Python 3.9 and 3.13, Node 22):
the baseline passes 0 of 35 (its own `node --test` passes), `reference.patch`
35. Twenty broken references each fail the check meant for them: in
validate.js a one-label domain, an untrimmed name, a missing length rule,
truthy terms, the first field by key order, a case-sensitive email name; in
the page no lang, an h4 left over, a described divider, an unlabelled
checkbox, a nav without a label, an error that is not live, a "here" link,
`outline: 0`, three colours too light or out of family, an undescribed
select, an onclick, and no focus in app.js.
