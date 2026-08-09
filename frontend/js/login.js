Auth.redirectIfLoggedIn();

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const errEl = document.getElementById("loginError");
  errEl.textContent = "";
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/auth/login`, {
    method: "POST",
    body: JSON.stringify({
      email: form.email.value,
      password: form.password.value,
    }),
  });
  if (!res.ok) {
    errEl.textContent = data.error || "Login failed";
    return;
  }
  Auth.setSession(data.token, data.user);
  window.location.href = "/index.html";
});
