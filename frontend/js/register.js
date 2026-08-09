Auth.redirectIfLoggedIn();

function parseLocationsInput(value) {
  return String(value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const errEl = document.getElementById("registerError");
  errEl.textContent = "";
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/auth/register`, {
    method: "POST",
    body: JSON.stringify({
      name: form.name.value,
      email: form.email.value,
      password: form.password.value,
      preferredLocations: parseLocationsInput(form.preferredLocations.value),
    }),
  });
  if (!res.ok) {
    errEl.textContent = data.error || "Registration failed";
    return;
  }
  Auth.setSession(data.token, data.user);
  window.location.href = "/index.html";
});
