const mongoose = require("mongoose");

const requirementsSchema = new mongoose.Schema(
  {
    position: String,
    subject: String,
    minimum_degree: String,
    accepted_degrees: { type: [String], default: [] },
    minimum_percentage: { type: Number, default: null },
    net_required: { type: Boolean, default: null },
    set_required: { type: Boolean, default: null },
    net_preferred: { type: Boolean, default: false },
    set_preferred: { type: Boolean, default: false },
    bed_required: { type: Boolean, default: null },
    phd_required: { type: Boolean, default: null },
    experience_required_years: { type: Number, default: null },
    experience_type: String,
    raw_qualification_text: { type: String, default: "" },
    notes: { type: [String], default: [] },
  },
  { _id: false }
);

const vacancySchema = new mongoose.Schema(
  {
    id: { type: String, required: true, unique: true, index: true },
    institution: { type: String, required: true },
    institution_type: {
      type: String,
      enum: ["school", "college", "university", "unknown"],
      default: "unknown",
    },
    institution_sector: {
      type: String,
      enum: ["government", "private", "unknown"],
      default: "unknown",
      index: true,
    },
    position: { type: String, required: true },
    subject: { type: String, default: "" },
    location: { type: String, default: "" },
    deadline: { type: String, default: null },
    source_url: { type: String, default: null },
    official_source: { type: Boolean, default: false },
    description: { type: String, default: "" },
    requirements: { type: requirementsSchema, default: () => ({}) },
    source: { type: String, default: "demo" },
    lastScrapedAt: { type: Date, default: Date.now },
  },
  { timestamps: true }
);

module.exports = mongoose.model("Vacancy", vacancySchema);
