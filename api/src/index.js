const { app, ensureDb, FRONTEND_DIR } = require("./app");
const { dbStatus } = require("./db");
const python = require("./services/pythonBridge");

const PORT = process.env.PORT || 3000;

async function start() {
  try {
    await ensureDb();
    console.log(`MongoDB connected (${dbStatus().name || "ok"})`);
  } catch (err) {
    console.error("MongoDB connection failed:", err.message);
    console.error(
      "Check api/.env DB_CONNECTION_URL, Atlas username/password, and Network Access (IP allowlist)."
    );
    process.exit(1);
  }

  app.listen(PORT, () => {
    console.log(`Node API listening on http://127.0.0.1:${PORT}`);
    console.log(`Frontend served from ${FRONTEND_DIR}`);
    console.log(`Python backend expected at ${python.PYTHON_BASE}`);
  });
}

start();
