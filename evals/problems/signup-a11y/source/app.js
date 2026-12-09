import { validateSignup } from "./validate.js";

const form = document.getElementById("signup");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const values = Object.fromEntries(data.entries());
  const errors = validateSignup(values);
  for (const [field, message] of Object.entries(errors)) {
    document.getElementById(field + "-error").textContent = message;
  }
  if (Object.keys(errors).length === 0) {
    document.getElementById("form-status").textContent = "Thanks!";
  }
});
