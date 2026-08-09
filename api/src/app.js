const path = require("path");
require("dotenv").config({ path: path.join(__dirname, "..", ".env") });

const express = require("express");
const cors = require("cors");
const vacancyRoutes = require("./routes/vacancies");
const profileRoutes = require("./routes/profile");
const cvRoutes = require("./routes/cv");
const authRoutes = require("./routes/auth");
const python = require("./services/pythonBridge");
const { connectDb, dbStatus } = require("./db");

const app = express();
const FRONTEND_DIR = path.join(__dirname, "..", "..", "frontend");

let dbReady = null;

function ensureDb() {
  if (!dbReady) {
    dbReady = connectDb().catch((err) => {
      dbReady = null;
      throw err;
    });
  }
  return dbReady;
}

app.use(cors());
app.use(express.json({ limit: "2mb" }));

app.use(async (_req, _res, next) => {
  try {
    await ensureDb();
    next();
  } catch (err) {
    next(err);
  }
});

app.get("/api/health", async (_req, res) => {
  const mongo = dbStatus();
  let pythonHealth = null;
  let pythonError = null;
  try {
    pythonHealth = await python.health();
  } catch (err) {
    pythonError = err.message;
  }

  const ok = mongo.readyState === 1;
  res.status(ok ? 200 : 503).json({
    status: ok ? "ok" : "degraded",
    service: "node-api",
    mongo,
    python: pythonHealth || { status: "down", error: pythonError },
    pythonBase: python.PYTHON_BASE,
  });
});

app.use("/api/auth", authRoutes);
app.use("/api/profile", profileRoutes);
app.use("/api/cv", cvRoutes);
app.use("/api", vacancyRoutes);

// Local/dev: serve frontend static files (Vercel serves frontend separately)
if (process.env.VERCEL !== "1") {
  app.use(express.static(FRONTEND_DIR));
  app.get("/", (_req, res) => {
    res.sendFile(path.join(FRONTEND_DIR, "index.html"));
  });
}

app.use((err, _req, res, _next) => {
  console.error(err);
  res.status(err.status || 500).json({
    error: err.message || "Server error",
  });
});

module.exports = { app, ensureDb, FRONTEND_DIR };
