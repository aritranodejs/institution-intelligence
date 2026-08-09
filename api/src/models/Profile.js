const mongoose = require("mongoose");

const educationSchema = new mongoose.Schema(
  {
    degree: { type: String, required: true },
    degree_custom: { type: String, default: "" },
    subject: { type: String, default: "" },
    specialization: { type: String, default: "" },
    major: { type: String, default: "" },
    minor: { type: String, default: "" },
    year: { type: Number, default: null },
    percentage: { type: Number, default: null },
  },
  { _id: false }
);

const additionalSchema = new mongoose.Schema(
  {
    type: { type: String, required: true },
    subject: { type: String, default: "" },
    held: { type: Boolean, default: false },
  },
  { _id: false }
);

const experienceSchema = new mongoose.Schema(
  {
    total_years: { type: Number, default: 0 },
    teaching_years: { type: Number, default: 0 },
    industry_years: { type: Number, default: 0 },
    relevant_subject_years: { type: Number, default: 0 },
  },
  { _id: false }
);

const profileSchema = new mongoose.Schema(
  {
    userKey: { type: String, required: true, unique: true, index: true },
    education: { type: [educationSchema], default: [] },
    additional: { type: [additionalSchema], default: [] },
    experience: { type: experienceSchema, default: () => ({}) },
  },
  { timestamps: true }
);

module.exports = mongoose.model("QualificationProfile", profileSchema);
