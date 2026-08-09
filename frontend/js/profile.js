window.APP_API = window.APP_API || "/api";

const ADDITIONAL_TYPES = [
  { type: "B.Ed", needsSubject: false },
  { type: "M.Ed", needsSubject: false },
  { type: "NET", needsSubject: true },
  { type: "SET", needsSubject: true },
  { type: "SLET", needsSubject: true },
  { type: "GATE", needsSubject: true },
  { type: "PhD", needsSubject: true },
  { type: "CTET", needsSubject: false },
  { type: "TET", needsSubject: false },
  { type: "Other teaching certification", needsSubject: true },
];

let cachedProfile = null;

function emptyProfile() {
  return {
    education: [],
    additional: ADDITIONAL_TYPES.map((t) => ({
      type: t.type,
      subject: "",
      held: false,
    })),
    experience: {
      total_years: 0,
      teaching_years: 0,
      industry_years: 0,
      relevant_subject_years: 0,
    },
  };
}

function mergeAdditional(defaults, saved) {
  const map = new Map((saved || []).map((a) => [a.type, a]));
  return defaults.map((d) => {
    const hit = map.get(d.type);
    return hit ? { ...d, ...hit } : d;
  });
}

function normalizeProfile(parsed) {
  const base = emptyProfile();
  if (!parsed) return base;
  return {
    education: Array.isArray(parsed.education) ? parsed.education : [],
    additional: mergeAdditional(base.additional, parsed.additional),
    experience: { ...base.experience, ...(parsed.experience || {}) },
  };
}

function loadProfile() {
  return cachedProfile ? normalizeProfile(cachedProfile) : emptyProfile();
}

async function fetchProfile() {
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/profile`);
  if (!res.ok) throw new Error(data.error || "Failed to load profile");
  cachedProfile = data.profile ? normalizeProfile(data.profile) : emptyProfile();
  return cachedProfile;
}

async function saveProfile(profile) {
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/profile`, {
    method: "PUT",
    body: JSON.stringify({ profile }),
  });
  if (!res.ok) throw new Error(data.error || "Failed to save profile");
  cachedProfile = normalizeProfile(data.profile);
  return cachedProfile;
}

async function clearProfile() {
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/profile`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(data.error || "Failed to clear profile");
  cachedProfile = emptyProfile();
  return cachedProfile;
}

function profileHasContent(profile) {
  return (
    (profile.education && profile.education.length > 0) ||
    (profile.additional || []).some((a) => a.held) ||
    (profile.experience && Number(profile.experience.total_years) > 0)
  );
}

function formatEducationLine(edu) {
  const degree =
    edu.degree === "Other" && edu.degree_custom ? edu.degree_custom : edu.degree;
  const subject = edu.subject || edu.specialization || "";
  return subject ? `${degree} ${subject}` : degree;
}

window.ProfileStore = {
  ADDITIONAL_TYPES,
  emptyProfile,
  loadProfile,
  fetchProfile,
  saveProfile,
  clearProfile,
  profileHasContent,
  formatEducationLine,
};
