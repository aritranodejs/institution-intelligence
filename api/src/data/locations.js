/**
 * Locality catalog for vacancy search.
 * Exact places the user picks are always matched.
 * Region keys expand to their member localities when selected.
 */

const REGION_LOCALITIES = {
  "Kolkata Metro": [
    "Kolkata",
    "Salt Lake",
    "New Town",
    "Rajarhat",
    "Dum Dum",
    "Belgachia",
    "Behala",
    "Tollygunge",
    "Jadavpur",
    "Garia",
    "Park Circus",
    "Ballygunge",
    "Howrah",
    "Shibpur",
    "Bally",
  ],
  "South 24 Parganas": [
    "Maheshtala",
    "Budge Budge",
    "Bawali",
    "Bakrahat",
    "Bakhra",
    "Baruipur",
    "Diamond Harbour",
    "Canning",
    "Sonarpur",
    "Rajpur Sonarpur",
    "Joynagar",
    "Kakdwip",
    "Namkhana",
    "Falta",
    "Bishnupur",
    "Amtala",
    "Joka",
    "Thakurpukur",
    "Batanagar",
    "Birlapur",
    "Pujali",
    "Nodakhali",
  ],
  "North 24 Parganas": [
    "Barrackpore",
    "Barasat",
    "Madhyamgram",
    "Naihati",
    "Bhatpara",
    "Habra",
    "Basirhat",
    "Bidhannagar",
    "Kamarhati",
    "Panihati",
    "Khardaha",
    "Titagarh",
  ],
  Howrah: [
    "Howrah",
    "Shibpur",
    "Bally",
    "Uluberia",
    "Sankrail",
    "Domjur",
    "Panchla",
    "Jagatballavpur",
  ],
  Hooghly: ["Chandannagar", "Serampore", "Chinsurah", "Bandel", "Uttarpara"],
  "West Bengal (major)": [
    "Kolkata",
    "Howrah",
    "Siliguri",
    "Durgapur",
    "Asansol",
    "Burdwan",
    "Kharagpur",
    "Haldia",
    "Malda",
    "Krishnanagar",
  ],
};

/** Spelling / alternate names for the SAME place (not broader regions). */
const PLACE_ALIASES = {
  "budge budge": ["budge budge", "budge-budge", "budgebudge", "বজবজ"],
  bawali: ["bawali", "বাওয়ালি"],
  maheshtala: ["maheshtala", "mahestala", "মহেশতলা"],
  bakrahat: ["bakrahat", "bakhra", "bakhra hat", "bakra hat"],
  bakhra: ["bakhra", "bakrahat", "bakhra hat"],
  kolkata: ["kolkata", "calcutta", "কলকাতা"],
  howrah: ["howrah", "হাওড়া"],
  "salt lake": ["salt lake", "bidhannagar", "saltlake"],
  "new town": ["new town", "newtown", "action area"],
  "diamond harbour": ["diamond harbour", "diamond harbor"],
  sonarpur: ["sonarpur", "rajpur sonarpur"],
  "rajpur sonarpur": ["rajpur sonarpur", "sonarpur"],
};

function allCatalogPlaces() {
  const set = new Set();
  Object.values(REGION_LOCALITIES).forEach((list) => {
    list.forEach((p) => set.add(p));
  });
  return [...set].sort((a, b) => a.localeCompare(b));
}

function normalizeKey(s) {
  return String(s || "")
    .trim()
    .toLowerCase()
    .replace(/[-_]+/g, " ")
    .replace(/\s+/g, " ");
}

/**
 * Expand user selections into match terms.
 * - Exact place always included
 * - Spelling aliases for same place
 * - If a region name is selected, include all localities in that region
 * - Does NOT auto-expand a small place into all of Kolkata
 */
function expandLocationSelections(locations = [], { includeRegionMembers = true } = {}) {
  const terms = new Set();

  for (const loc of locations || []) {
    const raw = String(loc || "").trim();
    if (!raw) continue;
    const key = normalizeKey(raw);
    terms.add(key);
    terms.add(raw);

    const aliases = PLACE_ALIASES[key];
    if (aliases) aliases.forEach((a) => terms.add(normalizeKey(a)));

    if (includeRegionMembers) {
      // Match region label (case-insensitive)
      const regionEntry = Object.entries(REGION_LOCALITIES).find(
        ([name]) => normalizeKey(name) === key
      );
      if (regionEntry) {
        regionEntry[1].forEach((place) => {
          const pk = normalizeKey(place);
          terms.add(pk);
          const pa = PLACE_ALIASES[pk];
          if (pa) pa.forEach((a) => terms.add(normalizeKey(a)));
        });
      }
    }
  }

  return [...terms].filter(Boolean);
}

module.exports = {
  REGION_LOCALITIES,
  PLACE_ALIASES,
  allCatalogPlaces,
  expandLocationSelections,
  normalizeKey,
};
