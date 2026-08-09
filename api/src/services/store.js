const Vacancy = require("../models/Vacancy");
const MatchResult = require("../models/MatchResult");
const Profile = require("../models/Profile");
const {
  expandLocationSelections,
  REGION_LOCALITIES,
  allCatalogPlaces,
} = require("../data/locations");

function userKeyFrom(req) {
  if (req.userKey) return req.userKey;
  if (req.user?.id) return req.user.id;
  return null;
}

async function upsertVacancies(vacancies, source = "live") {
  const ops = (vacancies || []).map((v) => ({
    updateOne: {
      filter: { id: v.id },
      update: {
        $set: {
          ...v,
          source,
          lastScrapedAt: new Date(),
        },
      },
      upsert: true,
    },
  }));
  if (!ops.length) return { upserted: 0, modified: 0 };
  const result = await Vacancy.bulkWrite(ops, { ordered: false });
  return {
    upserted: result.upsertedCount || 0,
    modified: result.modifiedCount || 0,
    matched: result.matchedCount || 0,
  };
}

async function listVacancies({
  query = "",
  institution_types,
  institution_sectors,
  locations,
  searchAnywhere = false,
} = {}) {
  const filter = {};
  if (institution_types?.length) {
    filter.institution_type = { $in: institution_types };
  }
  if (institution_sectors?.length) {
    filter.institution_sector = { $in: institution_sectors };
  }

  const and = [];

  if (query) {
    const rx = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i");
    and.push({
      $or: [
        { institution: rx },
        { position: rx },
        { subject: rx },
        { location: rx },
        { description: rx },
      ],
    });
  }

  if (!searchAnywhere && locations?.length) {
    const terms = expandLocationSelections(locations);
    and.push({
      $or: terms.map((t) => ({
        location: {
          $regex: String(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
          $options: "i",
        },
      })),
    });
  }

  if (and.length) filter.$and = and;

  const docs = await Vacancy.find(filter)
    .sort({ deadline: 1, institution: 1 })
    .lean();
  return docs.map(toVacancyPayload);
}

function toVacancyPayload(doc) {
  if (!doc) return null;
  const { _id, __v, createdAt, updatedAt, lastScrapedAt, source, ...rest } = doc;
  return {
    ...rest,
    _meta: { source, lastScrapedAt, updatedAt },
  };
}

async function upsertMatches(userKey, results) {
  const ops = (results || []).map((r) => ({
    updateOne: {
      filter: { userKey, vacancy_id: r.vacancy_id },
      update: { $set: { userKey, ...r } },
      upsert: true,
    },
  }));
  if (!ops.length) return { upserted: 0 };
  const result = await MatchResult.bulkWrite(ops, { ordered: false });
  return {
    upserted: result.upsertedCount || 0,
    modified: result.modifiedCount || 0,
  };
}

async function listMatches(userKey) {
  return MatchResult.find({ userKey }).lean();
}

async function getProfile(userKey) {
  return Profile.findOne({ userKey }).lean();
}

async function saveProfile(userKey, payload) {
  return Profile.findOneAndUpdate(
    { userKey },
    {
      $set: {
        userKey,
        education: payload.education || [],
        additional: payload.additional || [],
        experience: payload.experience || {},
      },
    },
    { upsert: true, new: true, setDefaultsOnInsert: true }
  ).lean();
}

async function deleteProfile(userKey) {
  await MatchResult.deleteMany({ userKey });
  return Profile.deleteOne({ userKey });
}

function getLocationCatalog() {
  return {
    regions: REGION_LOCALITIES,
    places: allCatalogPlaces(),
    note:
      "Pick exact localities (Budge Budge, Maheshtala, Bawali, Bakrahat, …) or a whole region. You can also type any custom place name.",
  };
}

async function purgeDemoVacancies() {
  const result = await Vacancy.deleteMany({
    $or: [
      { source: "demo" },
      { source: "demo_fallback" },
      { id: { $regex: /^demo-/ } },
    ],
  });
  return { deleted: result.deletedCount || 0 };
}

async function deleteVacancy(id) {
  const result = await Vacancy.deleteOne({ id });
  if (result.deletedCount) {
    await MatchResult.deleteMany({ vacancy_id: id });
  }
  return { deleted: result.deletedCount || 0 };
}

async function deleteVacancies(ids = []) {
  const list = (ids || []).filter(Boolean);
  if (!list.length) return { deleted: 0 };
  const result = await Vacancy.deleteMany({ id: { $in: list } });
  await MatchResult.deleteMany({ vacancy_id: { $in: list } });
  return { deleted: result.deletedCount || 0 };
}

async function clearAllVacancies() {
  const result = await Vacancy.deleteMany({});
  await MatchResult.deleteMany({});
  return { deleted: result.deletedCount || 0 };
}

module.exports = {
  userKeyFrom,
  expandLocationSelections,
  upsertVacancies,
  listVacancies,
  toVacancyPayload,
  upsertMatches,
  listMatches,
  getProfile,
  saveProfile,
  deleteProfile,
  getLocationCatalog,
  purgeDemoVacancies,
  deleteVacancy,
  deleteVacancies,
  clearAllVacancies,
};
