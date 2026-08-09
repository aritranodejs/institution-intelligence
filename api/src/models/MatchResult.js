const mongoose = require("mongoose");

const whySchema = new mongoose.Schema(
  {
    status: { type: String, enum: ["ok", "warn", "fail", "info"] },
    text: String,
  },
  { _id: false }
);

const matchSchema = new mongoose.Schema(
  {
    userKey: { type: String, required: true, index: true },
    vacancy_id: { type: String, required: true, index: true },
    score: { type: Number, required: true },
    category: {
      type: String,
      enum: ["strong", "possible", "not_matched"],
      required: true,
    },
    recommendation: {
      type: String,
      enum: [
        "recommended_to_check",
        "review_requirements",
        "low_qualification_match",
      ],
      required: true,
    },
    subject_match_type: {
      type: String,
      enum: ["exact", "related", "none", "unknown"],
      default: "unknown",
    },
    summary: String,
    why: { type: [whySchema], default: [] },
    missing: { type: [String], default: [] },
    disclaimer: String,
    details: { type: mongoose.Schema.Types.Mixed, default: {} },
  },
  { timestamps: true }
);

matchSchema.index({ userKey: 1, vacancy_id: 1 }, { unique: true });

module.exports = mongoose.model("MatchResult", matchSchema);
