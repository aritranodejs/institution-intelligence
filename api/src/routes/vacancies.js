const express = require("express");
const store = require("../services/store");
const python = require("../services/pythonBridge");
const User = require("../models/User");
const { requireAuth, optionalAuth } = require("../middleware/auth");

const router = express.Router();

async function resolveLocationFilter(req) {
  const bodyLocs = req.body?.locations;
  const queryLocs = req.query.locations
    ? String(req.query.locations)
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
    : null;

  let locations = Array.isArray(bodyLocs)
    ? bodyLocs
    : queryLocs;

  let searchAnywhere =
    req.body?.searchAnywhere === true || req.query.anywhere === "1";

  if (req.user?.id && (locations == null || locations.length === 0) && !searchAnywhere) {
    const user = await User.findById(req.user.id).lean();
    if (user) {
      if (user.searchAnywhere) {
        searchAnywhere = true;
        locations = [];
      } else {
        locations = user.preferredLocations || [];
      }
    }
  }

  if (req.body?.searchAnywhere === false) searchAnywhere = false;

  return {
    locations: locations || [],
    searchAnywhere: !!searchAnywhere,
  };
}

router.get("/locations/catalog", (_req, res) => {
  res.json(store.getLocationCatalog());
});

router.get("/vacancies", optionalAuth, async (req, res) => {
  try {
    const institution_types = req.query.types
      ? String(req.query.types).split(",").filter(Boolean)
      : undefined;
    const institution_sectors = req.query.sectors
      ? String(req.query.sectors).split(",").filter(Boolean)
      : undefined;
    const { locations, searchAnywhere } = await resolveLocationFilter(req);
    const vacancies = await store.listVacancies({
      query: req.query.q || "",
      institution_types,
      institution_sectors,
      locations,
      searchAnywhere,
    });
    res.json({
      source: "mongodb",
      count: vacancies.length,
      vacancies,
      locationFilter: { locations, searchAnywhere },
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.delete("/vacancies/:id", requireAuth, async (req, res) => {
  try {
    const result = await store.deleteVacancy(req.params.id);
    if (!result.deleted) {
      return res.status(404).json({ error: "Vacancy not found" });
    }
    res.json({ ok: true, ...result });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.post("/vacancies/delete", requireAuth, async (req, res) => {
  try {
    const ids = req.body?.ids || [];
    const result = await store.deleteVacancies(ids);
    res.json({ ok: true, ...result });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.delete("/vacancies", requireAuth, async (_req, res) => {
  try {
    const result = await store.clearAllVacancies();
    res.json({ ok: true, ...result, message: "All stored vacancies cleared" });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.post("/scrape", requireAuth, async (req, res) => {
  try {
    const { locations, searchAnywhere } = await resolveLocationFilter(req);
    const payload = {
      ...(req.body || {}),
      locations: searchAnywhere ? [] : locations,
    };
    delete payload.use_demo;

    const purged = await store.purgeDemoVacancies();
    const data = await python.scrape(payload);
    const persist = await store.upsertVacancies(
      data.vacancies || [],
      data.source || "live"
    );
    const vacancies = await store.listVacancies({
      query: req.body?.query || "",
      institution_types: req.body?.institution_types,
      institution_sectors: req.body?.institution_sectors,
      locations,
      searchAnywhere,
    });
    res.json({
      ...data,
      vacancies,
      count: vacancies.length,
      persisted: persist,
      purgedDemo: purged,
      storage: "mongodb",
      locationFilter: { locations, searchAnywhere },
    });
  } catch (err) {
    res.status(err.status || 502).json({
      error: err.message,
      hint: "Is the Python backend running on port 8000?",
    });
  }
});

router.get("/sources", requireAuth, async (_req, res) => {
  try {
    const data = await python.listSources();
    res.json(data);
  } catch (err) {
    res.status(err.status || 502).json({ error: err.message });
  }
});

router.post("/extract", requireAuth, async (req, res) => {
  try {
    const data = await python.extract(req.body);
    res.json(data);
  } catch (err) {
    res.status(err.status || 502).json({ error: err.message });
  }
});

router.post("/match", requireAuth, async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    const data = await python.matchOne(req.body);
    await store.upsertMatches(userKey, [data]);
    res.json({ ...data, storage: "mongodb", userKey });
  } catch (err) {
    res.status(err.status || 502).json({ error: err.message });
  }
});

router.post("/match/batch", requireAuth, async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    let profile = req.body?.profile;
    let vacancies = req.body?.vacancies;
    const { locations, searchAnywhere } = await resolveLocationFilter(req);

    if (!profile) {
      const doc = await store.getProfile(userKey);
      if (!doc) {
        return res.status(400).json({
          error: "No qualification profile found. Save a profile first.",
        });
      }
      profile = {
        education: (doc.education || []).map((e) => ({
          degree:
            e.degree === "Other" && e.degree_custom
              ? e.degree_custom
              : e.degree,
          subject: e.subject || "",
          specialization: e.specialization || "",
          major: e.major || "",
          minor: e.minor || "",
          year: e.year,
          percentage: e.percentage,
        })),
        additional: (doc.additional || [])
          .filter((a) => a.held)
          .map((a) => ({
            type: a.type,
            subject: a.subject || "",
            held: true,
          })),
        experience: doc.experience || {},
      };
    }

    if (!vacancies?.length) {
      vacancies = await store.listVacancies({
        query: req.body?.query || "",
        institution_types: req.body?.institution_types,
        institution_sectors: req.body?.institution_sectors,
        locations,
        searchAnywhere,
      });
    }

    const data = await python.matchBatch({ profile, vacancies });
    await store.upsertMatches(userKey, data.results || []);
    res.json({
      ...data,
      storage: "mongodb",
      userKey,
      vacancyCount: vacancies.length,
      locationFilter: { locations, searchAnywhere },
    });
  } catch (err) {
    res.status(err.status || 502).json({ error: err.message });
  }
});

router.get("/matches", requireAuth, async (req, res) => {
  try {
    const userKey = store.userKeyFrom(req);
    const results = await store.listMatches(userKey);
    res.json({ userKey, count: results.length, results });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

module.exports = router;
