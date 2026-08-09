if (!Auth.requireAuthPage()) {
  /* redirected to login */
}

const state = {
  vacancies: [],
  matchesById: {},
  bestOnly: false,
  selectedId: null,
  user: Auth.getUser(),
  latestCvParse: null,
};

const els = {
  viewDashboard: document.getElementById("view-dashboard"),
  viewLocations: document.getElementById("view-locations"),
  viewProfile: document.getElementById("view-profile"),
  viewTitle: document.getElementById("viewTitle"),
  viewLede: document.getElementById("viewLede"),
  healthBadge: document.getElementById("healthBadge"),
  profileSummaryBody: document.getElementById("profileSummaryBody"),
  educationList: document.getElementById("educationList"),
  additionalGrid: document.getElementById("additionalGrid"),
  profileForm: document.getElementById("profileForm"),
  vacancyBody: document.getElementById("vacancyBody"),
  detailPanel: document.getElementById("detailPanel"),
  detailTitle: document.getElementById("detailTitle"),
  detailBody: document.getElementById("detailBody"),
  saveStatus: document.getElementById("saveStatus"),
  userChip: document.getElementById("userChip"),
  locationBanner: document.getElementById("locationBanner"),
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(str) {
  return escapeHtml(str).replace(/'/g, "&#39;");
}

function switchView(view) {
  els.viewDashboard.hidden = view !== "dashboard";
  els.viewLocations.hidden = view !== "locations";
  els.viewProfile.hidden = view !== "profile";

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });

  if (view === "dashboard") {
    els.viewTitle.textContent = "Vacancies";
    els.viewLede.textContent =
      "Discover teaching vacancies near your preferred locations and match them to your qualifications.";
  } else if (view === "locations") {
    els.viewTitle.textContent = "Search Locations";
    els.viewLede.textContent =
      "Set the cities or regions where you want to find vacancies.";
    hydrateLocationsForm();
  } else {
    els.viewTitle.textContent = "My Qualification Profile";
    els.viewLede.textContent =
      "Enter degrees, certifications, and experience — or upload a CV. Saved to your account in MongoDB.";
  }
}

function renderUserChip() {
  const user = state.user || Auth.getUser();
  if (!user) {
    els.userChip.textContent = "";
    return;
  }
  els.userChip.innerHTML = `<strong>${escapeHtml(user.name)}</strong><div class="muted small">${escapeHtml(user.email)}</div>`;
}

function renderLocationBanner() {
  const user = state.user || Auth.getUser();
  if (!user) return;
  if (user.searchAnywhere) {
    els.locationBanner.textContent = "Location filter: Anywhere (no city restriction)";
    return;
  }
  const locs = user.preferredLocations || [];
  els.locationBanner.textContent = locs.length
    ? `Searching in: ${locs.join(", ")}`
    : "No preferred locations set — open Search Locations first.";
}

function parseLocationsInput(value) {
  return String(value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

let selectedLocations = [];
let locationCatalog = { regions: {}, places: [] };

function syncHiddenLocationsInput() {
  const hidden = document.getElementById("preferredLocationsInput");
  if (hidden) hidden.value = selectedLocations.join(", ");
}

function renderSelectedLocs() {
  const box = document.getElementById("selectedLocs");
  if (!box) return;
  selectedLocations = selectedLocations
    .map((s) => String(s || "").trim())
    .filter(Boolean);
  if (!selectedLocations.length) {
    box.innerHTML = `<span class="muted small">No places selected yet.</span>`;
    syncHiddenLocationsInput();
    return;
  }
  box.innerHTML = selectedLocations
    .map(
      (loc) =>
        `<button type="button" class="chip selected-loc" data-loc="${escapeAttr(loc)}">${escapeHtml(loc)}</button>`
    )
    .join("");
  box.querySelectorAll(".selected-loc").forEach((btn) => {
    btn.addEventListener("click", () => toggleLocation(btn.dataset.loc, false));
  });
  syncHiddenLocationsInput();
  document.querySelectorAll(".chip.loc-pick").forEach((chip) => {
    chip.classList.toggle(
      "on",
      selectedLocations.some(
        (s) => s.toLowerCase() === chip.dataset.loc.toLowerCase()
      )
    );
  });
}

function toggleLocation(loc, forceAdd) {
  const name = String(loc || "").trim();
  if (!name) return;
  const idx = selectedLocations.findIndex(
    (s) => s.toLowerCase() === name.toLowerCase()
  );
  if (forceAdd === false || (forceAdd == null && idx >= 0)) {
    if (idx >= 0) selectedLocations.splice(idx, 1);
  } else if (idx < 0) {
    selectedLocations.push(name);
  }
  renderSelectedLocs();
}

function renderLocationCatalog(filter = "") {
  const root = document.getElementById("locationCatalog");
  if (!root) return;
  const q = filter.trim().toLowerCase();
  const regions = locationCatalog.regions || {};
  let html = "";

  Object.entries(regions).forEach(([region, places]) => {
    const regionMatch = !q || region.toLowerCase().includes(q);
    const cleanPlaces = (places || []).map((p) => String(p || "").trim()).filter(Boolean);
    const filtered = cleanPlaces.filter(
      (p) => regionMatch || p.toLowerCase().includes(q)
    );
    if (!filtered.length && !regionMatch) return;
    const showPlaces = q ? filtered : cleanPlaces;
    if (!showPlaces.length && !regionMatch) return;
    html += `<div class="loc-region">
      <h4>
        <button type="button" class="chip loc-pick" data-loc="${escapeAttr(region)}">${escapeHtml(region)} (whole region)</button>
      </h4>
      <div class="chip-row">
        ${showPlaces
          .map(
            (p) =>
              `<button type="button" class="chip loc-pick" data-loc="${escapeAttr(p)}">${escapeHtml(p)}</button>`
          )
          .join("")}
      </div>
    </div>`;
  });

  if (!html) {
    html = `<p class="muted">No catalog matches. Use “Add typed place” for custom names.</p>`;
  }
  root.innerHTML = html;
  root.querySelectorAll(".chip.loc-pick").forEach((chip) => {
    chip.classList.toggle(
      "on",
      selectedLocations.some(
        (s) => s.toLowerCase() === chip.dataset.loc.toLowerCase()
      )
    );
    chip.addEventListener("click", () => toggleLocation(chip.dataset.loc));
  });
}

async function loadLocationCatalog() {
  try {
    const { res, data } = await Auth.apiFetch(
      `${window.APP_API}/locations/catalog`
    );
    if (res.ok) {
      locationCatalog = data;
      renderLocationCatalog(
        document.getElementById("locationSearchInput")?.value || ""
      );
    }
  } catch (err) {
    console.warn(err);
  }
}

function hydrateLocationsForm() {
  const user = state.user || Auth.getUser() || {};
  selectedLocations = [...(user.preferredLocations || [])]
    .map((s) => String(s || "").trim())
    .filter(Boolean);
  document.getElementById("prefSearchAnywhere").checked = !!user.searchAnywhere;
  renderSelectedLocs();
  renderLocationCatalog(
    document.getElementById("locationSearchInput")?.value || ""
  );
}

function currentSearchLocations() {
  const override = parseLocationsInput(
    document.getElementById("locationOverride").value
  );
  if (override.length) return { locations: override, searchAnywhere: false };
  if (document.getElementById("searchAnywhereToggle").checked) {
    return { locations: [], searchAnywhere: true };
  }
  const user = state.user || Auth.getUser() || {};
  if (user.searchAnywhere) return { locations: [], searchAnywhere: true };
  return {
    locations: selectedLocations.length
      ? selectedLocations
      : user.preferredLocations || [],
    searchAnywhere: false,
  };
}

function selectedTypes() {
  return [...document.querySelectorAll("#typeFilters input:checked")].map(
    (i) => i.value
  );
}

function selectedSectors() {
  return [...document.querySelectorAll("#sectorFilters input:checked")].map(
    (i) => i.value
  );
}

async function checkHealth() {
  try {
    const res = await fetch(`${window.APP_API}/health`);
    const data = await res.json();
    const mongoOk = data.mongo?.readyState === 1;
    const pyOk = data.python?.status === "ok";
    if (mongoOk && pyOk) {
      els.healthBadge.textContent = "Services are OK";
      els.healthBadge.classList.remove("bad");
    } else if (!mongoOk) {
      els.healthBadge.textContent = "Database down";
      els.healthBadge.classList.add("bad");
    } else {
      els.healthBadge.textContent = "Backend services down";
      els.healthBadge.classList.add("bad");
    }
  } catch {
    els.healthBadge.textContent = "API unreachable";
    els.healthBadge.classList.add("bad");
  }
}

function renderProfileSummary() {
  const profile = ProfileStore.loadProfile();
  if (!ProfileStore.profileHasContent(profile)) {
    els.profileSummaryBody.innerHTML = `<p class="muted">No profile saved yet.</p>`;
    return;
  }
  const edu = profile.education
    .map((e) => `<li>✓ ${escapeHtml(ProfileStore.formatEducationLine(e))}</li>`)
    .join("");
  const held = profile.additional.filter((a) => a.held);
  const missingCommon = ["B.Ed", "NET"].filter(
    (t) => !held.some((a) => a.type === t)
  );
  const addLines = [
    ...held.map((a) => {
      const sub = a.subject ? ` (${a.subject})` : "";
      return `<li>✓ ${escapeHtml(a.type)}${escapeHtml(sub)}</li>`;
    }),
    ...missingCommon.map((t) => `<li>✗ ${t}</li>`),
  ];
  if (Number(profile.experience.total_years) > 0) {
    addLines.unshift(
      `<li>✓ ${profile.experience.total_years} years total experience</li>`
    );
  }
  els.profileSummaryBody.innerHTML = `
    <div><strong>Education</strong><ul>${edu || "<li class='muted'>None</li>"}</ul></div>
    <div><strong>Additional</strong><ul>${addLines.join("") || "<li class='muted'>None</li>"}</ul></div>
  `;
}

const DEGREE_OPTIONS = [
  "B.A.",
  "B.Sc.",
  "B.Com.",
  "BCA",
  "B.Tech",
  "B.E.",
  "M.A.",
  "M.Sc.",
  "M.Com.",
  "MCA",
  "M.Tech",
  "M.E.",
  "MBA",
  "B.Ed",
  "M.Ed",
  "PhD",
  "Diploma",
  "Other",
];

function normalizeDegreeForForm(degree) {
  const raw = String(degree || "").trim();
  if (!raw) return { degree: "Other", degree_custom: "" };
  const hit = DEGREE_OPTIONS.find(
    (d) => d.toLowerCase() === raw.toLowerCase()
  );
  if (hit) return { degree: hit, degree_custom: "" };
  // Fuzzy: MSc → M.Sc.
  const compact = raw.replace(/\./g, "").replace(/\s+/g, "").toLowerCase();
  const fuzzy = DEGREE_OPTIONS.find(
    (d) => d.replace(/\./g, "").replace(/\s+/g, "").toLowerCase() === compact
  );
  if (fuzzy) return { degree: fuzzy, degree_custom: "" };
  return { degree: "Other", degree_custom: raw };
}

function addEducationRow(data = {}) {
  const tpl = document.getElementById("eduRowTemplate");
  const node = tpl.content.firstElementChild.cloneNode(true);
  node.querySelector(".edu-label").textContent = `Qualification ${
    els.educationList.children.length + 1
  }`;
  const set = (name, value) => {
    const input = node.querySelector(`[name="${name}"]`);
    if (input && value != null && value !== "") input.value = value;
  };
  const deg = normalizeDegreeForForm(data.degree);
  set("degree", deg.degree);
  set(
    "degree_custom",
    data.degree_custom || deg.degree_custom || ""
  );
  set("subject", data.subject || "");
  set("specialization", data.specialization || "");
  set("major", data.major || "");
  set("minor", data.minor || "");
  set("year", data.year ?? "");
  set("percentage", data.percentage ?? "");
  node.querySelector(".remove-edu").addEventListener("click", () => {
    node.remove();
    [...els.educationList.children].forEach((card, i) => {
      card.querySelector(".edu-label").textContent = `Qualification ${i + 1}`;
    });
  });
  els.educationList.appendChild(node);
}

function renderAdditionalGrid(profile) {
  els.additionalGrid.innerHTML = "";
  ProfileStore.ADDITIONAL_TYPES.forEach((meta) => {
    const saved = (profile.additional || []).find((a) => a.type === meta.type) || {
      held: false,
      subject: "",
    };
    const div = document.createElement("div");
    div.className = "add-item";
    div.innerHTML = `
      <label class="row">
        <input type="checkbox" data-add-type="${escapeAttr(meta.type)}" ${saved.held ? "checked" : ""} />
        ${escapeHtml(meta.type)}
      </label>
      ${
        meta.needsSubject
          ? `<label>Subject
              <input type="text" data-add-subject="${escapeAttr(meta.type)}"
                value="${escapeAttr(saved.subject || "")}"
                placeholder="e.g. Computer Science and Applications" />
            </label>`
          : ""
      }
    `;
    els.additionalGrid.appendChild(div);
  });
}

function hydrateProfileForm() {
  const profile = ProfileStore.loadProfile();
  els.educationList.innerHTML = "";
  if (!profile.education.length) {
    addEducationRow({ degree: "B.Sc.", subject: "Computer Science" });
    addEducationRow({
      degree: "MCA",
      subject: "Computer Applications",
      specialization: "Computer Science",
    });
  } else {
    profile.education.forEach(addEducationRow);
  }
  renderAdditionalGrid(profile);
  const exp = profile.experience || {};
  els.profileForm.total_years.value = exp.total_years ?? 0;
  els.profileForm.teaching_years.value = exp.teaching_years ?? 0;
  els.profileForm.industry_years.value = exp.industry_years ?? 0;
  els.profileForm.relevant_subject_years.value = exp.relevant_subject_years ?? 0;
}

function readProfileFromForm() {
  const education = [...els.educationList.children].map((card) => {
    const g = (name) => card.querySelector(`[name="${name}"]`)?.value?.trim() || "";
    const year = g("year");
    const percentage = g("percentage");
    return {
      degree: g("degree"),
      degree_custom: g("degree_custom"),
      subject: g("subject"),
      specialization: g("specialization"),
      major: g("major"),
      minor: g("minor"),
      year: year ? Number(year) : null,
      percentage: percentage ? Number(percentage) : null,
    };
  });

  const additional = ProfileStore.ADDITIONAL_TYPES.map((meta) => {
    const held = !!document.querySelector(
      `[data-add-type="${meta.type.replace(/"/g, '\\"')}"]`
    )?.checked;
    const subject =
      document.querySelector(
        `[data-add-subject="${meta.type.replace(/"/g, '\\"')}"]`
      )?.value?.trim() || "";
    return { type: meta.type, held, subject };
  });

  return {
    education,
    additional,
    experience: {
      total_years: Number(els.profileForm.total_years.value || 0),
      teaching_years: Number(els.profileForm.teaching_years.value || 0),
      industry_years: Number(els.profileForm.industry_years.value || 0),
      relevant_subject_years: Number(
        els.profileForm.relevant_subject_years.value || 0
      ),
    },
  };
}

function profileForApi(profile) {
  return {
    education: (profile.education || []).map((e) => ({
      degree:
        e.degree === "Other" && e.degree_custom ? e.degree_custom : e.degree,
      subject: e.subject || "",
      specialization: e.specialization || "",
      major: e.major || "",
      minor: e.minor || "",
      year: e.year,
      percentage: e.percentage,
    })),
    additional: (profile.additional || [])
      .filter((a) => a.held)
      .map((a) => ({ type: a.type, subject: a.subject || "", held: true })),
    experience: profile.experience,
  };
}

function recommendationLabel(rec) {
  if (rec === "recommended_to_check")
    return { text: "RECOMMENDED TO CHECK", cls: "strong" };
  if (rec === "review_requirements")
    return { text: "REVIEW REQUIREMENTS", cls: "possible" };
  return { text: "LOW QUALIFICATION MATCH", cls: "weak" };
}

function categoryLabel(cat) {
  if (cat === "strong") return { emoji: "🟢", text: "Strong", cls: "strong" };
  if (cat === "possible")
    return { emoji: "🟡", text: "Possible", cls: "possible" };
  return { emoji: "🔴", text: "Not Matched", cls: "not_matched" };
}

function formatDeadline(d) {
  if (!d) return "—";
  const dt = new Date(d);
  if (Number.isNaN(dt.getTime())) return d;
  return dt.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function filteredRows() {
  const matchFilter = document.getElementById("matchFilter").value;
  const minScore = Number(document.getElementById("minScore").value || 0);
  const tableQ = (document.getElementById("tableFilter")?.value || "")
    .trim()
    .toLowerCase();
  const tableLoc = (document.getElementById("tableLocationFilter")?.value || "")
    .trim()
    .toLowerCase();

  let rows = state.vacancies.map((v) => ({
    vacancy: v,
    match: state.matchesById[v.id] || null,
  }));

  if (state.bestOnly) {
    rows = rows.filter(
      (r) =>
        r.match &&
        (r.match.category === "strong" || r.match.category === "possible")
    );
  }
  if (matchFilter !== "all") {
    rows = rows.filter((r) => r.match && r.match.category === matchFilter);
  }
  rows = rows.filter((r) => {
    if (!r.match) return minScore <= 0;
    return r.match.score >= minScore;
  });

  if (tableLoc) {
    rows = rows.filter((r) =>
      (r.vacancy.location || "").toLowerCase().includes(tableLoc)
    );
  }
  if (tableQ) {
    rows = rows.filter((r) => {
      const v = r.vacancy;
      const blob = [
        v.institution,
        v.position,
        v.subject,
        v.location,
        v.description,
      ]
        .join(" ")
        .toLowerCase();
      return blob.includes(tableQ);
    });
  }

  rows.sort((a, b) => {
    const sa = a.match ? a.match.score : -1;
    const sb = b.match ? b.match.score : -1;
    if (sb !== sa) return sb - sa;
    const da = a.vacancy.deadline || "9999-99-99";
    const db = b.vacancy.deadline || "9999-99-99";
    if (da !== db) return da.localeCompare(db);
    return (a.vacancy.location || "").localeCompare(b.vacancy.location || "");
  });
  return rows;
}

function renderTable() {
  const rows = filteredRows();
  if (!state.vacancies.length) {
    els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">Run a search to load vacancies.</td></tr>`;
    return;
  }
  if (!rows.length) {
    els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">No vacancies match the current filters.</td></tr>`;
    return;
  }

  els.vacancyBody.innerHTML = rows
    .map(({ vacancy: v, match: m }) => {
      const cat = m ? categoryLabel(m.category) : null;
      const rec = m ? recommendationLabel(m.recommendation) : null;
      const matchCell = m
        ? `<span class="match-pill ${cat.cls}">${cat.emoji} ${m.score}%</span>`
        : `<span class="muted">Save a profile to match</span>`;
      const recCell = rec
        ? `<span class="rec-pill ${rec.cls}">${rec.text}</span>`
        : "—";
      const sourceBtn = v.source_url
        ? `<a class="btn ghost" href="${escapeAttr(v.source_url)}" target="_blank" rel="noopener" data-stop="1">Source</a>`
        : "";
      return `
        <tr class="clickable" data-id="${escapeAttr(v.id)}">
          <td>
            <strong>${escapeHtml(v.institution)}</strong>
            <div class="muted small">${escapeHtml(v.institution_type)} · ${escapeHtml(v.institution_sector || "unknown")}</div>
          </td>
          <td>${escapeHtml(v.position)}</td>
          <td>${escapeHtml(v.subject || "—")}</td>
          <td>${escapeHtml(formatDeadline(v.deadline))}</td>
          <td>${escapeHtml(v.location || "—")}</td>
          <td>${matchCell}</td>
          <td>${recCell}</td>
          <td class="row-actions table-actions" data-stop="1">
            ${sourceBtn}
            <button type="button" class="btn danger delete-vacancy" data-id="${escapeAttr(v.id)}">Delete</button>
          </td>
        </tr>`;
    })
    .join("");

  els.vacancyBody.querySelectorAll("tr.clickable").forEach((tr) => {
    tr.addEventListener("click", (e) => {
      if (e.target.closest("[data-stop]")) return;
      showDetail(tr.dataset.id);
    });
  });
  els.vacancyBody.querySelectorAll(".delete-vacancy").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = btn.dataset.id;
      if (!confirm("Delete this vacancy from your stored results?")) return;
      const { res, data } = await Auth.apiFetch(
        `${window.APP_API}/vacancies/${encodeURIComponent(id)}`,
        { method: "DELETE" }
      );
      if (!res.ok) {
        alert(data.error || "Delete failed");
        return;
      }
      state.vacancies = state.vacancies.filter((v) => v.id !== id);
      delete state.matchesById[id];
      if (state.selectedId === id) els.detailPanel.hidden = true;
      renderTable();
    });
  });
}

function statusIcon(status) {
  if (status === "ok") return "✓";
  if (status === "warn") return "⚠";
  if (status === "fail") return "✗";
  return "•";
}

function showDetail(id) {
  const vacancy = state.vacancies.find((v) => v.id === id);
  const match = state.matchesById[id];
  if (!vacancy) return;
  state.selectedId = id;
  els.detailPanel.hidden = false;
  els.detailTitle.textContent = `${vacancy.position} — ${vacancy.institution}`;
  const req = vacancy.requirements || {};

  let matchHtml = `<p class="muted">Save a qualification profile to see relevance scoring.</p>`;
  if (match) {
    const cat = categoryLabel(match.category);
    const rec = recommendationLabel(match.recommendation);
    const why = (match.why || [])
      .map(
        (w) =>
          `<li class="${escapeAttr(w.status)}">${escapeHtml(statusIcon(w.status))} ${escapeHtml(w.text)}</li>`
      )
      .join("");
    const missing = (match.missing || [])
      .map((m) => `<li>${escapeHtml(m)}</li>`)
      .join("");
    matchHtml = `
      <p><span class="match-pill ${cat.cls}">${cat.emoji} ${match.score}% — ${cat.text} Match</span>
         <span class="rec-pill ${rec.cls}" style="margin-left:0.4rem">${rec.text}</span></p>
      <p>${escapeHtml(match.summary)}</p>
      <h3>Why</h3>
      <ul class="why-list">${why}</ul>
      ${missing ? `<h3>Missing / unclear</h3><ul>${missing}</ul>` : ""}
      <p class="disclaimer-banner">${escapeHtml(match.disclaimer || "")}</p>
    `;
  }

  els.detailBody.innerHTML = `
    <p class="muted small">${escapeHtml(vacancy.location || "")} · Deadline ${escapeHtml(formatDeadline(vacancy.deadline))}
      ${
        vacancy.source_url
          ? ` · <a class="btn ghost" style="display:inline-flex;padding:0.2rem 0.5rem" href="${escapeAttr(vacancy.source_url)}" target="_blank" rel="noopener">Open source page</a>`
          : ""
      }
    </p>
    <div class="form-actions" style="margin:0.5rem 0 0.8rem">
      <button type="button" class="btn danger" id="detailDeleteBtn">Delete this vacancy</button>
    </div>
    <h3>Stated requirements</h3>
    <pre style="white-space:pre-wrap;font-family:var(--mono);font-size:0.82rem;background:var(--table-head);padding:0.7rem;border-radius:8px;">${escapeHtml(
      JSON.stringify(
        {
          position: req.position,
          subject: req.subject,
          minimumDegree: req.minimum_degree,
          acceptedDegrees: req.accepted_degrees,
          minimumPercentage: req.minimum_percentage,
          netRequired: req.net_required,
          bedRequired: req.bed_required,
        },
        null,
        2
      )
    )}</pre>
    <h3>Qualification match</h3>
    ${matchHtml}
  `;

  document.getElementById("detailDeleteBtn")?.addEventListener("click", async () => {
    if (!confirm("Delete this vacancy?")) return;
    const { res, data } = await Auth.apiFetch(
      `${window.APP_API}/vacancies/${encodeURIComponent(id)}`,
      { method: "DELETE" }
    );
    if (!res.ok) {
      alert(data.error || "Delete failed");
      return;
    }
    state.vacancies = state.vacancies.filter((v) => v.id !== id);
    delete state.matchesById[id];
    els.detailPanel.hidden = true;
    renderTable();
  });
}

async function rematchAll() {
  const profile = ProfileStore.loadProfile();
  if (!ProfileStore.profileHasContent(profile) || !state.vacancies.length) {
    state.matchesById = {};
    renderTable();
    return;
  }
  try {
    const { res, data } = await Auth.apiFetch(`${window.APP_API}/match/batch`, {
      method: "POST",
      body: JSON.stringify({
        profile: profileForApi(profile),
        vacancies: state.vacancies,
      }),
    });
    if (!res.ok) throw new Error(data.error || "Match failed");
    state.matchesById = {};
    (data.results || []).forEach((r) => {
      state.matchesById[r.vacancy_id] = r;
    });
    renderTable();
  } catch (err) {
    console.error(err);
    renderTable();
  }
}

async function scrapeVacancies() {
  const query = document.getElementById("searchQuery").value.trim();
  const btn = document.getElementById("scrapeBtn");
  const { locations, searchAnywhere } = currentSearchLocations();
  const institutionTypes = selectedTypes();
  const institutionSectors = selectedSectors();
  if (!institutionTypes.length || !institutionSectors.length) {
    els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">Select at least one institution type and one ownership option.</td></tr>`;
    return;
  }
  if (!searchAnywhere && !locations.length) {
    els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">Set preferred locations first, or enable Search anywhere.</td></tr>`;
    switchView("locations");
    return;
  }
  btn.disabled = true;
  btn.textContent = "Searching…";
  try {
    const { res, data } = await Auth.apiFetch(`${window.APP_API}/scrape`, {
      method: "POST",
      body: JSON.stringify({
        query,
        institution_types: institutionTypes,
        institution_sectors: institutionSectors,
        locations,
        searchAnywhere,
      }),
    });
    if (!res.ok) throw new Error(data.error || "Scrape failed");
    state.vacancies = data.vacancies || [];
    state.bestOnly = false;
    if (data.locationFilter) {
      const reports = data.source_reports || [];
      const okSources = reports.filter((r) => r.ok).length;
      const base = data.locationFilter.searchAnywhere
        ? `Found ${data.count} live vacancies (anywhere)`
        : `Found ${data.count} live vacancies in: ${(data.locationFilter.locations || []).join(", ") || "—"}`;
      els.locationBanner.textContent = `${base} · sources ok ${okSources}/${data.sources_tried || 0}`;
      if (data.note) {
        els.locationBanner.title = data.note;
      }
    }
    if (!state.vacancies.length) {
      els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">${escapeHtml(
        data.note ||
          "No live vacancies found for these locations/sources. Add URLs in python/scraper/sources.json."
      )}</td></tr>`;
    } else {
      await rematchAll();
    }
  } catch (err) {
    els.vacancyBody.innerHTML = `<tr><td colspan="8" class="empty">${escapeHtml(err.message)}</td></tr>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Search Vacancies";
  }
}

async function loadVacanciesFromDb() {
  try {
    const { locations, searchAnywhere } = currentSearchLocations();
    if (!searchAnywhere && !locations.length) return;
    const params = new URLSearchParams({
      types: selectedTypes().join(","),
      sectors: selectedSectors().join(","),
    });
    if (searchAnywhere) params.set("anywhere", "1");
    else params.set("locations", locations.join(","));
    const { res, data } = await Auth.apiFetch(
      `${window.APP_API}/vacancies?${params}`
    );
    if (!res.ok) throw new Error(data.error || "Failed to load vacancies");
    if (data.vacancies?.length) {
      state.vacancies = data.vacancies;
      await rematchAll();
    }
  } catch (err) {
    console.warn(err);
  }
}

function applyParsedProfileToForm(parsedProfile) {
  if (!parsedProfile) return;
  const current = readProfileFromForm();
  const education =
    parsedProfile.education?.length > 0
      ? parsedProfile.education
      : current.education;

  els.educationList.innerHTML = "";
  if (!education.length) addEducationRow();
  else education.forEach((edu) => addEducationRow(edu));

  const heldMap = new Map(
    (parsedProfile.additional || []).map((a) => [a.type, a])
  );
  const mergedAdditional = ProfileStore.ADDITIONAL_TYPES.map((meta) => {
    const fromCv = heldMap.get(meta.type);
    const existing = (current.additional || []).find((a) => a.type === meta.type);
    if (fromCv) {
      return {
        type: meta.type,
        held: true,
        subject: fromCv.subject || existing?.subject || "",
      };
    }
    return existing || { type: meta.type, held: false, subject: "" };
  });
  renderAdditionalGrid({ additional: mergedAdditional });

  const exp = parsedProfile.experience || {};
  if (exp.total_years != null) els.profileForm.total_years.value = exp.total_years;
  if (exp.teaching_years != null)
    els.profileForm.teaching_years.value = exp.teaching_years;
  if (exp.industry_years != null)
    els.profileForm.industry_years.value = exp.industry_years;
  if (exp.relevant_subject_years != null) {
    els.profileForm.relevant_subject_years.value = exp.relevant_subject_years;
  }
}

/* events */
function closeMobileNav() {
  document.body.classList.remove("nav-open");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (backdrop) backdrop.hidden = true;
}
function openMobileNav() {
  document.body.classList.add("nav-open");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (backdrop) backdrop.hidden = false;
}

document.getElementById("menuToggle")?.addEventListener("click", () => {
  if (document.body.classList.contains("nav-open")) closeMobileNav();
  else openMobileNav();
});
document.getElementById("sidebarBackdrop")?.addEventListener("click", closeMobileNav);

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    switchView(btn.dataset.view);
    closeMobileNav();
  });
});
document
  .getElementById("editProfileBtn")
  .addEventListener("click", () => {
    switchView("profile");
    closeMobileNav();
  });
document.getElementById("logoutBtn").addEventListener("click", () => {
  Auth.clearSession();
  window.location.href = "/login.html";
});
document.getElementById("scrapeBtn").addEventListener("click", scrapeVacancies);
document.getElementById("bestMatchesBtn").addEventListener("click", () => {
  state.bestOnly = true;
  document.getElementById("matchFilter").value = "all";
  document.getElementById("minScore").value = "0";
  renderTable();
});
document.getElementById("matchFilter").addEventListener("change", () => {
  state.bestOnly = false;
  renderTable();
});
document.getElementById("minScore").addEventListener("change", renderTable);
document.getElementById("tableFilter")?.addEventListener("input", renderTable);
document
  .getElementById("tableLocationFilter")
  ?.addEventListener("input", renderTable);
document.getElementById("clearVacanciesBtn")?.addEventListener("click", async () => {
  if (!confirm("Clear ALL stored vacancies from the database?")) return;
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/vacancies`, {
    method: "DELETE",
  });
  if (!res.ok) {
    alert(data.error || "Clear failed");
    return;
  }
  state.vacancies = [];
  state.matchesById = {};
  els.detailPanel.hidden = true;
  renderTable();
  els.locationBanner.textContent = `Cleared ${data.deleted || 0} vacancies.`;
});

function applyTheme(theme) {
  const next = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("ii_theme", next);
  const btn = document.getElementById("themeToggle");
  if (btn) btn.textContent = next === "dark" ? "Theme: Dark" : "Theme: Light";
}

document.getElementById("themeToggle")?.addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme") || "light";
  applyTheme(cur === "dark" ? "light" : "dark");
});
applyTheme(localStorage.getItem("ii_theme") || "light");

document.getElementById("closeDetail").addEventListener("click", () => {
  els.detailPanel.hidden = true;
});
document.getElementById("addEducationBtn").addEventListener("click", () =>
  addEducationRow()
);

els.profileForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await ProfileStore.saveProfile(readProfileFromForm());
    els.saveStatus.textContent = "Saved to MongoDB.";
    renderProfileSummary();
    if (state.vacancies.length) rematchAll();
  } catch (err) {
    els.saveStatus.textContent = err.message;
  }
});

document.getElementById("clearProfileBtn").addEventListener("click", async () => {
  try {
    await ProfileStore.clearProfile();
    hydrateProfileForm();
    renderProfileSummary();
    els.saveStatus.textContent = "Profile cleared.";
    state.matchesById = {};
    renderTable();
  } catch (err) {
    els.saveStatus.textContent = err.message;
  }
});

document.getElementById("locationsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  syncHiddenLocationsInput();
  const preferredLocations = [...selectedLocations];
  const searchAnywhere = document.getElementById("prefSearchAnywhere").checked;
  const status = document.getElementById("locationsStatus");
  if (!searchAnywhere && !preferredLocations.length) {
    status.textContent = "Select at least one place, or enable Search anywhere.";
    return;
  }
  const { res, data } = await Auth.apiFetch(`${window.APP_API}/auth/me/locations`, {
    method: "PUT",
    body: JSON.stringify({ preferredLocations, searchAnywhere }),
  });
  if (!res.ok) {
    status.textContent = data.error || "Failed to save";
    return;
  }
  state.user = data.user;
  Auth.setSession(Auth.getToken(), data.user);
  document.getElementById("searchAnywhereToggle").checked = !!data.user.searchAnywhere;
  renderLocationBanner();
  status.textContent = `Saved ${preferredLocations.length} location(s). Run Search Vacancies.`;
});

document.getElementById("locationSearchInput")?.addEventListener("input", (e) => {
  renderLocationCatalog(e.target.value);
});

document.getElementById("addCustomLocationBtn")?.addEventListener("click", () => {
  const input = document.getElementById("locationSearchInput");
  const name = input.value.trim();
  if (!name) return;
  toggleLocation(name, true);
  input.value = "";
  renderLocationCatalog("");
});

document.getElementById("locationSearchInput")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    document.getElementById("addCustomLocationBtn")?.click();
  }
});

document.getElementById("parseCvBtn").addEventListener("click", async () => {
  const input = document.getElementById("cvFile");
  const status = document.getElementById("cvStatus");
  const review = document.getElementById("cvReview");
  const btn = document.getElementById("parseCvBtn");
  const summaryEl = document.getElementById("cvSummary");
  if (!input.files?.length) {
    status.textContent = "Choose a CV file first.";
    return;
  }
  const file = input.files[0];
  if (file.size > 12 * 1024 * 1024) {
    status.textContent = "File too large (max 12MB).";
    return;
  }
  const body = new FormData();
  body.append("file", file);
  status.textContent = "Parsing CV… this can take a few seconds.";
  review.hidden = true;
  if (summaryEl) {
    summaryEl.hidden = true;
    summaryEl.innerHTML = "";
  }
  btn.disabled = true;
  try {
    const { res, data } = await Auth.apiFetch(`${window.APP_API}/cv/parse`, {
      method: "POST",
      body,
    });
    if (!res.ok) {
      throw new Error(
        [data.error, data.hint].filter(Boolean).join(" — ") || "CV parse failed"
      );
    }
    state.latestCvParse = data;
    const warnings = [
      ...(data.extraction?.warnings || []),
      ...(data.parsed?.notes || []),
      ...(data.accuracy_tips || []),
    ];
    document.getElementById("cvMeta").innerHTML = `
      <p><strong>${escapeHtml(data.filename || file.name)}</strong></p>
      <p>Method: <code>${escapeHtml(data.extraction?.method || "unknown")}</code>
         · Chars: ${Number(data.extraction?.char_count || 0)}
         · Confidence: <strong>${escapeHtml(data.parsed?.confidence || "n/a")}</strong></p>
      <ul>${warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>
    `;

    const profile = data.parsed?.profile;
    if (summaryEl && profile) {
      const eduLines = (profile.education || [])
        .map((e) => {
          const deg = e.degree || "?";
          const sub = e.subject ? ` — ${e.subject}` : "";
          const yr = e.year ? ` (${e.year})` : "";
          const pct = e.percentage != null ? ` · ${e.percentage}%` : "";
          return `<li>${escapeHtml(deg + sub + yr + pct)}</li>`;
        })
        .join("");
      const addLines = (profile.additional || [])
        .map((a) => {
          const sub = a.subject ? ` (${a.subject})` : "";
          return `<li>${escapeHtml(a.type + sub)}</li>`;
        })
        .join("");
      const exp = profile.experience || {};
      summaryEl.innerHTML = `
        <strong>Detected fields</strong>
        <p class="small muted" style="margin:0.25rem 0 0">Education</p>
        <ul>${eduLines || "<li class='muted'>None detected</li>"}</ul>
        <p class="small muted" style="margin:0.25rem 0 0">Additional</p>
        <ul>${addLines || "<li class='muted'>None detected</li>"}</ul>
        <p class="small">Experience — total: ${Number(exp.total_years || 0)},
          teaching: ${Number(exp.teaching_years || 0)},
          industry: ${Number(exp.industry_years || 0)}</p>
      `;
      summaryEl.hidden = false;
    }

    document.getElementById("cvRawText").textContent = data.raw_text || "(no text)";
    review.hidden = false;
    status.textContent = data.ok
      ? "Parsed — review fields, then Apply to form, then Save Profile."
      : "Could not extract useful text. Try a text PDF/DOCX, or fill the form manually.";
    review.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    status.textContent = err.message;
  } finally {
    btn.disabled = false;
  }
});

document.getElementById("applyCvBtn").addEventListener("click", () => {
  const profile = state.latestCvParse?.parsed?.profile;
  if (!profile) {
    document.getElementById("cvStatus").textContent =
      "Nothing to apply — parse a CV with readable text first.";
    return;
  }
  applyParsedProfileToForm(profile);
  document.getElementById("cvStatus").textContent =
    "Applied to form below. Review every field, then click Save Profile.";
  document.getElementById("educationList")?.scrollIntoView({
    behavior: "smooth",
    block: "start",
  });
});

document.getElementById("dismissCvBtn").addEventListener("click", () => {
  state.latestCvParse = null;
  document.getElementById("cvReview").hidden = true;
  document.getElementById("cvStatus").textContent = "";
  document.getElementById("cvFile").value = "";
  const summaryEl = document.getElementById("cvSummary");
  if (summaryEl) {
    summaryEl.hidden = true;
    summaryEl.innerHTML = "";
  }
});

async function boot() {
  checkHealth();
  try {
    const { res, data } = await Auth.apiFetch(`${window.APP_API}/auth/me`);
    if (res.ok) {
      state.user = data.user;
      Auth.setSession(Auth.getToken(), data.user);
    }
  } catch (err) {
    console.warn(err);
  }

  renderUserChip();
  renderLocationBanner();
  await loadLocationCatalog();
  hydrateLocationsForm();
  document.getElementById("searchAnywhereToggle").checked = !!(
    state.user || Auth.getUser()
  )?.searchAnywhere;

  try {
    await ProfileStore.fetchProfile();
  } catch (err) {
    console.warn(err);
  }
  hydrateProfileForm();
  renderProfileSummary();
  switchView("dashboard");
  await loadVacanciesFromDb();
}

boot();
