const mongoose = require("mongoose");

async function connectDb() {
  const uri = process.env.DB_CONNECTION_URL || process.env.MONGODB_URI;
  if (!uri) {
    throw new Error(
      "Missing DB_CONNECTION_URL (or MONGODB_URI) in api/.env"
    );
  }
  mongoose.set("strictQuery", true);
  await mongoose.connect(uri);
  return mongoose.connection;
}

function dbStatus() {
  const states = ["disconnected", "connected", "connecting", "disconnecting"];
  return {
    state: states[mongoose.connection.readyState] || "unknown",
    readyState: mongoose.connection.readyState,
    name: mongoose.connection.name || null,
  };
}

module.exports = { connectDb, dbStatus };
