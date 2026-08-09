const fetch = require("node-fetch");
const FormData = require("form-data");

const PYTHON_BASE = process.env.PYTHON_API_URL || "http://127.0.0.1:8000";

async function pythonFetch(path, options = {}) {
  const url = `${PYTHON_BASE}${path}`;
  const headers = { ...(options.headers || {}) };
  if (options.json !== false && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(url, {
    ...options,
    headers,
  });

  const text = await res.text();
  let body;
  try {
    body = text ? JSON.parse(text) : {};
  } catch {
    body = { raw: text };
  }

  if (!res.ok) {
    const detail = body.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
          : body.error || `Python API error ${res.status}`;
    const err = new Error(msg);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}

async function health() {
  return pythonFetch("/health");
}

async function scrape(payload) {
  return pythonFetch("/scrape", {
    method: "POST",
    body: JSON.stringify(payload || {}),
  });
}

async function listSources() {
  return pythonFetch("/sources");
}

async function extract(payload) {
  return pythonFetch("/extract", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

async function matchOne(payload) {
  return pythonFetch("/match", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

async function matchBatch(payload) {
  return pythonFetch("/match/batch", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

async function parseCv(fileBuffer, filename, contentType) {
  const form = new FormData();
  form.append("file", fileBuffer, {
    filename: filename || "cv.pdf",
    contentType: contentType || "application/octet-stream",
  });
  const url = `${PYTHON_BASE}/cv/parse`;
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller
    ? setTimeout(() => controller.abort(), 120000)
    : null;
  try {
    const res = await fetch(url, {
      method: "POST",
      body: form,
      headers: form.getHeaders(),
      signal: controller?.signal,
    });
    const text = await res.text();
    let body;
    try {
      body = text ? JSON.parse(text) : {};
    } catch {
      body = { raw: text };
    }
    if (!res.ok) {
      const detail = body.detail;
      const msg =
        typeof detail === "string"
          ? detail
          : Array.isArray(detail)
            ? detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
            : body.error || `Python API error ${res.status}`;
      const err = new Error(msg);
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  } catch (err) {
    if (err.name === "AbortError") {
      const e = new Error("CV parse timed out (120s). Try a smaller text PDF/DOCX.");
      e.status = 504;
      throw e;
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }
}

module.exports = {
  PYTHON_BASE,
  health,
  scrape,
  listSources,
  extract,
  matchOne,
  matchBatch,
  parseCv,
};
