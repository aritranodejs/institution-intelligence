const mongoose = require("mongoose");

const cvUploadSchema = new mongoose.Schema(
  {
    userKey: { type: String, required: true, index: true },
    filename: String,
    contentType: String,
    size: Number,
    extractionMethod: String,
    confidence: String,
    charCount: Number,
    warnings: { type: [String], default: [] },
    rawTextPreview: { type: String, default: "" },
    parsedProfile: { type: mongoose.Schema.Types.Mixed, default: null },
    appliedToProfile: { type: Boolean, default: false },
  },
  { timestamps: true }
);

module.exports = mongoose.model("CvUpload", cvUploadSchema);
