// Hidden tests of validate.js. Run in the working copy:
//   node check_validate.mjs
// Prints "FAIL validate <name>: <why>" per failing test and, last,
// "validate checks: N passed, M failed".
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const tests = [];
const test = (name, fn) => tests.push([name, fn]);

let mod = null;
let loadError = null;
try {
  mod = await import(pathToFileURL(path.resolve("validate.js")).href);
} catch (err) {
  loadError = err;
}
const missing = ["isValidEmail", "validateSignup", "firstInvalidField"].filter((n) => typeof mod?.[n] !== "function");
if (!loadError && missing.length) {
  loadError = new Error(`validate.js does not export ${missing.join(", ")}`);
}

const GOOD = {
  name: "Ada Lovelace", email: "ada@example.org", password: "analytical1engine",
  confirm: "analytical1engine", plot: "medium", terms: true, newsletter: false,
};
const v = (changes) => mod.validateSignup({ ...GOOD, ...changes });

test("isValidEmail accepts addresses", () => {
  for (const ok of ["a@b.co", "name.surname+tag@mail.example.org", "  ada@example.org  ", "x@sub.domain.museum"]) {
    assert.equal(mod.isValidEmail(ok), true, ok);
  }
});

test("isValidEmail rejects malformed addresses", () => {
  for (const bad of ["", "ada", "ada@", "@example.org", "ada@example", "ada@@example.org", "a@b@c.org",
                     "ada @example.org", "ada@exa mple.org", "ada@example.", "ada@.org", "ada@example..org"]) {
    assert.equal(mod.isValidEmail(bad), false, JSON.stringify(bad));
  }
});

test("a good form has no errors", () => {
  assert.deepEqual(v({}), {});
  assert.deepEqual(v({ newsletter: true, plot: "small" }), {});
});

test("missing values count as empty or false", () => {
  assert.deepEqual(mod.validateSignup({}), {
    name: "Enter your name.",
    email: "Enter your email address.",
    password: "Enter a password.",
    confirm: "Confirm your password.",
    plot: "Choose a plot size.",
    terms: "Accept the garden rules to continue.",
  });
});

test("only fields with problems are in the result", () => {
  assert.deepEqual(v({ plot: "" }), { plot: "Choose a plot size." });
});

test("name: empty after trimming", () => {
  assert.deepEqual(v({ name: "   " }), { name: "Enter your name." });
});

test("name: at most 80 characters after trimming", () => {
  assert.deepEqual(v({ name: "x".repeat(80) }), {});
  assert.deepEqual(v({ name: "  " + "x".repeat(80) + "  " }), {});
  assert.deepEqual(v({ name: "x".repeat(81) }), { name: "Name must be at most 80 characters." });
});

test("email: empty and invalid", () => {
  assert.deepEqual(v({ email: "  " }).email, "Enter your email address.");
  assert.deepEqual(v({ email: "ada@example" }).email, "Enter a valid email address, like name@example.com.");
});

test("email: surrounding spaces are fine", () => {
  assert.deepEqual(v({ email: " ada@example.org " }), {});
});

test("password: empty", () => {
  assert.equal(v({ password: "", confirm: "" }).password, "Enter a password.");
});

test("password: at least 12 characters", () => {
  assert.equal(v({ password: "abc123def45", confirm: "abc123def45" }).password,
    "Password must be at least 12 characters.");
  assert.deepEqual(v({ password: "abc123def456", confirm: "abc123def456" }), {});
});

test("password: a letter and a number", () => {
  const msg = "Password must contain a letter and a number.";
  assert.equal(v({ password: "abcdefghijklm", confirm: "abcdefghijklm" }).password, msg);
  assert.equal(v({ password: "1234567890123", confirm: "1234567890123" }).password, msg);
  assert.equal(v({ password: "äöüßéèêëç1234", confirm: "äöüßéèêëç1234" }).password, msg);
});

test("password: not the email name, ignoring case", () => {
  const msg = "Password must not contain your email name.";
  assert.equal(v({ password: "my-ADA-garden-1", confirm: "my-ADA-garden-1" }).password, msg);
  assert.equal(v({ email: " Lovelace@example.org", password: "xxlovelace2024",
                   confirm: "xxlovelace2024" }).password, msg);
});

test("password: short email names are allowed", () => {
  assert.deepEqual(v({ email: "al@example.org", password: "pal-friend-42", confirm: "pal-friend-42" }), {});
});

test("password: the first failing rule wins", () => {
  assert.equal(v({ password: "ada", confirm: "ada" }).password, "Password must be at least 12 characters.");
  assert.equal(v({ password: "ada-lovelace-x", confirm: "ada-lovelace-x" }).password,
    "Password must contain a letter and a number.");
});

test("confirm: empty and different", () => {
  assert.deepEqual(v({ confirm: "" }), { confirm: "Confirm your password." });
  assert.deepEqual(v({ confirm: "analytical1enginE" }), { confirm: "Passwords do not match." });
});

test("plot: only the three sizes", () => {
  for (const plot of ["small", "medium", "large"]) assert.deepEqual(v({ plot }), {});
  for (const plot of ["", "Small", "huge", " small"]) {
    assert.deepEqual(v({ plot }), { plot: "Choose a plot size." }, plot);
  }
});

test("terms: must be true", () => {
  for (const terms of [false, undefined, "true", 1]) {
    assert.deepEqual(v({ terms }), { terms: "Accept the garden rules to continue." }, String(terms));
  }
});

test("newsletter does not matter", () => {
  assert.deepEqual(v({ newsletter: true }), {});
  assert.deepEqual(v({ newsletter: undefined }), {});
});

test("firstInvalidField follows the form's order", () => {
  assert.equal(mod.firstInvalidField({}), null);
  assert.equal(mod.firstInvalidField({ terms: "x", confirm: "y" }), "confirm");
  assert.equal(mod.firstInvalidField({ plot: "x", email: "y", terms: "z" }), "email");
  assert.equal(mod.firstInvalidField(mod.validateSignup({})), "name");
});

let failed = 0;
for (const [name, fn] of tests) {
  try {
    if (loadError) throw loadError;
    await fn();
  } catch (err) {
    failed += 1;
    const why = String(err && err.message ? err.message : err).split("\n")[0].slice(0, 200);
    console.log(`FAIL validate ${name}: ${why}`);
  }
}
console.log(`validate checks: ${tests.length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
