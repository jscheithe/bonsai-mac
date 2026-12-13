# Plan

Goal:
Work in this repository: the signup page of a community garden (index.html,
styles.css, app.js, validate.js; tests in test/, run with `node --test`). It
failed an accessibility review, and its validation lets almost anything
through. Fix both. Change only index.html, styles.css, app.js, validate.js
and files in test/; no frameworks, no dependencies, no build step. Keep the
page's content, ids and names as they are unless a point below says
otherwise.

Accessibility (index.html and styles.css):
1. The page declares its language: <html lang="en">.
2. Every image has an alt attribute: the logo's describes it and contains
   "Riverside Community Garden"; the decorative divider has alt="".
3. Every input (except buttons) and the select has a <label> whose for
   attribute is the control's id and whose text is not empty. Placeholders
   are not labels. The checkbox texts become their labels.
4. The "Sign up" control is a real <button type="submit"> inside the form,
   with the text "Sign up"; nothing in the page uses onclick attributes.
5. Exactly one h1, and heading levels never skip one going down the page
   (the h4s become h2s).
6. The page structure uses landmarks: one <header>, one <nav> with
   aria-label="Main", one <main> containing the form, one <footer>.
7. name, email, password, confirm, plot and terms have the required
   attribute. The email input has type="email". autocomplete is "name" on
   name, "email" on email and "new-password" on password and confirm.
8. Each of those six controls has aria-describedby naming its error element
   (<id>-error); password names "password-hint password-error". Each error
   element has aria-live="polite". The form-status element has role="status".
9. No link text is "click here", "here", "read more" or "more" (any case,
   ignoring spaces and punctuation): the rules link says "garden rules", the
   footer link says "contact us".
10. styles.css never removes the focus outline (no outline: none or
    outline: 0) and has a :focus-visible rule that sets an outline.
11. The colours stay in :root as six-digit hex custom properties, and each
    pair has a contrast ratio of at least 4.5:1 (WCAG 2): --text, --muted,
    --error and --link on --bg, and --button-text on --button-bg. Keep --bg
    #ffffff and keep each colour's hue family (gray stays gray, red stays red,
    blue stays blue, green stays green).

Validation (validate.js, an ES module; the hidden tests import it in Node):
- isValidEmail(text) is true only when text, after trimming spaces at both
  ends, has no whitespace, exactly one "@", a non-empty part before it, and a
  part after it made of at least two non-empty labels separated by dots.
- validateSignup(values) gets an object with the strings name, email,
  password, confirm and plot, and the booleans terms and newsletter (a
  missing string counts as "", a missing boolean as false). It returns an
  object with one message per field that has a problem, and {} when there is
  none. Per field, the first rule that fails gives the message:
  name:     empty after trimming -> "Enter your name."
            more than 80 characters after trimming ->
            "Name must be at most 80 characters."
  email:    empty after trimming -> "Enter your email address."
            not isValidEmail -> "Enter a valid email address, like name@example.com."
  password: empty -> "Enter a password."
            fewer than 12 characters -> "Password must be at least 12 characters."
            no letter (a-z, A-Z) or no digit -> "Password must contain a letter and a number."
            contains the part of the trimmed email before the "@" when that
            part has 3 or more characters, ignoring case ->
            "Password must not contain your email name."
  confirm:  empty -> "Confirm your password."
            not equal to password -> "Passwords do not match."
  plot:     not "small", "medium" or "large" -> "Choose a plot size."
  terms:    not true -> "Accept the garden rules to continue."
- firstInvalidField(errors) returns the first field with a message, in the
  form's order (name, email, password, confirm, plot, terms), or null.

The form (app.js): on submit, validate (terms and newsletter as booleans);
for every field put its message, or nothing, into its error element and set
aria-invalid="true" on invalid controls (remove it from valid ones); focus the
first invalid control; with no errors, show "Thanks! We'll be in touch." in
the form-status element. app.js imports validateSignup and firstInvalidField
from ./validate.js.

Add tests for validate.js in test/ for the rules above; `node --test` must
pass.

Status: done
Next: (none)

## Acceptance criteria
- index.html: <html lang="en">; exactly one h1; no h4 (h4s became h2s);
  one <header>, one <nav aria-label="Main">, one <main> containing the form,
  one <footer>.
- All images have alt; logo alt contains "Riverside Community Garden";
  divider alt="". Every input/select has a non-empty <label for> matching the
  control id (checkbox texts become labels); no placeholder-only fields.
- <button type="submit"> with text "Sign up" inside the form; no onclick
  attributes anywhere.
- name/email/password/confirm/plot/terms have required; email is
  type="email"; autocomplete is "name"/"email"/"new-password" as specified.
- The six controls have aria-describedby = "<id>-error" (password:
  "password-hint password-error"); each error element has aria-live="polite";
  #form-status has role="status".
- No link text is click here/here/read more/more (any case); rules link says
  "garden rules", footer link says "contact us".
- styles.css: no outline: none / outline: 0; a :focus-visible rule sets an
  outline. :root colours are six-digit hex; contrast >= 4.5:1 for --text,
  --muted, --error, --link on --bg (#ffffff, unchanged) and --button-text on
  --button-bg; hue families preserved (gray/red/blue/green).
- validate.js exports isValidEmail, validateSignup, firstInvalidField with
  the exact messages and rules from the goal; test/validate.test.js covers
  them and `node --test` passes.
- app.js submits -> validates (terms/newsletter as booleans), writes each
  message into its error element, sets aria-invalid="true" on invalid
  controls (removed when valid), focuses the first invalid control, and with
  no errors shows "Thanks! We'll be in touch." in #form-status; imports
  validateSignup and firstInvalidField from ./validate.js.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - index.html: language, landmarks, headings (points 1, 5, 6)
- [x] T2 - index.html: image alt attributes and field labels (points 2, 3)
- [x] T3 - index.html: real submit button and link text (points 4, 9)
- [x] T4 - index.html: required/autocomplete/aria attributes (points 7, 8)
- [x] T5 - styles.css: keep focus outline and add :focus-visible (point 10)
- [x] T6 - styles.css: colour contrast at least 4.5:1 (point 11)
- [x] T7 - validate.js: isValidEmail plus its test group
- [x] T8 - validate.js: validateSignup rules plus its test group
- [x] T9 - validate.js: firstInvalidField plus its test group
- [x] T10 - app.js: submit handler with errors, aria-invalid, focus, form-status
- [x] T11 - Final full check: node --test and all accessibility points

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (see per-task read_ranges in state.json)
- Last evidence: (none)
- Open questions: (none)
