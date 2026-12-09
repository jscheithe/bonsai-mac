import { test } from "node:test";
import assert from "node:assert/strict";

import { validateSignup } from "../validate.js";

test("an empty form has errors", () => {
  const errors = validateSignup({});
  assert.ok(errors.name);
  assert.ok(errors.email);
});
