const { app, ensureDb } = require("./src/app");

// Warm the DB connection on cold start
ensureDb().catch((err) => {
  console.error("Mongo warm-up failed:", err.message);
});

module.exports = app;
