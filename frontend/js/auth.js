/** Shared frontend config — do not redeclare API in other files. */
window.APP_API = window.APP_API || "/api";

const AUTH_TOKEN_KEY = "ii_auth_token";
const AUTH_USER_KEY = "ii_auth_user";

function getToken() {
  return localStorage.getItem(AUTH_TOKEN_KEY) || "";
}

function getUser() {
  try {
    const raw = localStorage.getItem(AUTH_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function setSession(token, user) {
  localStorage.setItem(AUTH_TOKEN_KEY, token);
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
}

function clearSession() {
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_USER_KEY);
}

function isLoggedIn() {
  return !!getToken();
}

async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...options, headers });
  let data = {};
  try {
    data = await res.json();
  } catch {
    data = {};
  }
  if (res.status === 401) {
    clearSession();
    if (!window.location.pathname.endsWith("/login.html") &&
        !window.location.pathname.endsWith("/register.html")) {
      window.location.href = "/login.html";
    }
  }
  return { res, data };
}

function requireAuthPage() {
  if (!isLoggedIn()) {
    window.location.href = "/login.html";
    return false;
  }
  return true;
}

function redirectIfLoggedIn() {
  if (isLoggedIn()) {
    window.location.href = "/index.html";
    return true;
  }
  return false;
}

window.Auth = {
  AUTH_TOKEN_KEY,
  getToken,
  getUser,
  setSession,
  clearSession,
  isLoggedIn,
  apiFetch,
  requireAuthPage,
  redirectIfLoggedIn,
};
