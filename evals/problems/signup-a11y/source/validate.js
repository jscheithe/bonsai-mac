// Checks the signup form's values before they are sent.

export function validateSignup(values) {
  const errors = {};
  for (const field of ["name", "email", "password"]) {
    if (!values[field]) {
      errors[field] = "Required";
    }
  }
  return errors;
}
