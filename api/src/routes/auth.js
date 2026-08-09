const express = require("express");
const bcrypt = require("bcryptjs");
const User = require("../models/User");
const { signToken, requireAuth } = require("../middleware/auth");

const router = express.Router();

function publicUser(user) {
  return {
    id: String(user._id),
    email: user.email,
    name: user.name,
    preferredLocations: user.preferredLocations || [],
    searchAnywhere: !!user.searchAnywhere,
  };
}

router.post("/register", async (req, res) => {
  try {
    const email = String(req.body.email || "")
      .trim()
      .toLowerCase();
    const name = String(req.body.name || "").trim();
    const password = String(req.body.password || "");
    const preferredLocations = normalizeLocations(req.body.preferredLocations);

    if (!email || !name || password.length < 6) {
      return res.status(400).json({
        error: "Name, email, and password (min 6 chars) are required",
      });
    }

    const exists = await User.findOne({ email }).lean();
    if (exists) {
      return res.status(409).json({ error: "Email already registered" });
    }

    const passwordHash = await bcrypt.hash(password, 10);
    const user = await User.create({
      email,
      name,
      passwordHash,
      preferredLocations,
      searchAnywhere: preferredLocations.length === 0,
    });

    const token = signToken(user);
    res.status(201).json({ ok: true, token, user: publicUser(user) });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.post("/login", async (req, res) => {
  try {
    const email = String(req.body.email || "")
      .trim()
      .toLowerCase();
    const password = String(req.body.password || "");
    const user = await User.findOne({ email });
    if (!user) {
      return res.status(401).json({ error: "Invalid email or password" });
    }
    const ok = await bcrypt.compare(password, user.passwordHash);
    if (!ok) {
      return res.status(401).json({ error: "Invalid email or password" });
    }
    const token = signToken(user);
    res.json({ ok: true, token, user: publicUser(user) });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.get("/me", requireAuth, async (req, res) => {
  try {
    const user = await User.findById(req.user.id);
    if (!user) return res.status(404).json({ error: "User not found" });
    res.json({ user: publicUser(user) });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.put("/me/locations", requireAuth, async (req, res) => {
  try {
    const preferredLocations = normalizeLocations(req.body.preferredLocations);
    let searchAnywhere = !!req.body.searchAnywhere;
    if (typeof req.body.searchAnywhere !== "boolean") {
      searchAnywhere = preferredLocations.length === 0;
    }

    const user = await User.findByIdAndUpdate(
      req.user.id,
      { $set: { preferredLocations, searchAnywhere } },
      { new: true }
    );
    if (!user) return res.status(404).json({ error: "User not found" });
    res.json({
      ok: true,
      user: publicUser(user),
      message: "Search locations updated",
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

function normalizeLocations(raw) {
  if (!raw) return [];
  const list = Array.isArray(raw)
    ? raw
    : String(raw)
        .split(/[,|\n]/)
        .map((s) => s.trim())
        .filter(Boolean);
  const seen = new Set();
  const out = [];
  for (const item of list) {
    const cleaned = String(item).trim().replace(/\s+/g, " ");
    if (!cleaned) continue;
    const key = cleaned.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(cleaned);
  }
  return out.slice(0, 80);
}

module.exports = router;
