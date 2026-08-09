const express = require("express");
const store = require("../services/store");
const { requireAuth } = require("../middleware/auth");

const router = express.Router();

router.use(requireAuth);

router.get("/", async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    const doc = await store.getProfile(userKey);
    if (!doc) {
      return res.json({ userKey, profile: null });
    }
    const { _id, __v, userKey: _uk, createdAt, updatedAt, ...profile } = doc;
    res.json({
      userKey,
      profile,
      updatedAt,
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.put("/", async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    const payload = req.body?.profile || req.body;
    const doc = await store.saveProfile(userKey, payload);
    const { _id, __v, userKey: _uk, createdAt, updatedAt, ...profile } = doc;
    res.json({
      ok: true,
      userKey,
      profile,
      updatedAt,
      message: "Profile saved to MongoDB",
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.delete("/", async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    await store.deleteProfile(userKey);
    res.json({ ok: true, userKey, message: "Profile and matches deleted from MongoDB" });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

module.exports = router;
