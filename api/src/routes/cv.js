const express = require("express");
const multer = require("multer");
const python = require("../services/pythonBridge");
const store = require("../services/store");
const CvUpload = require("../models/CvUpload");
const { requireAuth } = require("../middleware/auth");

const router = express.Router();
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 12 * 1024 * 1024 },
  fileFilter(_req, file, cb) {
    const name = (file.originalname || "").toLowerCase();
    const ok =
      name.endsWith(".pdf") ||
      name.endsWith(".docx") ||
      name.endsWith(".png") ||
      name.endsWith(".jpg") ||
      name.endsWith(".jpeg") ||
      name.endsWith(".webp") ||
      (file.mimetype || "").startsWith("image/") ||
      file.mimetype === "application/pdf" ||
      file.mimetype ===
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
    if (!ok) {
      return cb(new Error("Unsupported file. Use PDF, DOCX, PNG, JPG, or WEBP."));
    }
    cb(null, true);
  },
});

router.post("/parse", requireAuth, (req, res) => {
  upload.single("file")(req, res, async (multerErr) => {
    if (multerErr) {
      const msg =
        multerErr.code === "LIMIT_FILE_SIZE"
          ? "File too large (max 12MB)."
          : multerErr.message || "Upload failed";
      return res.status(400).json({ error: msg });
    }
    try {
      if (!req.file) {
        return res
          .status(400)
          .json({ error: "No file uploaded. Choose a PDF or DOCX first." });
      }
      const userKey = store.userKeyFrom(req);
      const result = await python.parseCv(
        req.file.buffer,
        req.file.originalname,
        req.file.mimetype
      );

      let cvUploadId = null;
      try {
        const record = await CvUpload.create({
          userKey,
          filename: req.file.originalname,
          contentType: req.file.mimetype,
          size: req.file.size,
          extractionMethod: result.extraction?.method,
          confidence: result.parsed?.confidence,
          charCount: result.extraction?.char_count,
          warnings: [
            ...(result.extraction?.warnings || []),
            ...(result.parsed?.notes || []),
          ],
          rawTextPreview: (result.raw_text || "").slice(0, 4000),
          parsedProfile: result.parsed?.profile || null,
          appliedToProfile: false,
        });
        cvUploadId = record._id;
      } catch (auditErr) {
        console.warn("CV audit save failed:", auditErr.message);
      }

      res.json({
        ...result,
        storage: "mongodb",
        cvUploadId,
        userKey,
      });
    } catch (err) {
      res.status(err.status || 502).json({
        error: err.message,
        hint: "Is the Python backend running? For scanned CVs, Tesseract OCR may be required.",
      });
    }
  });
});

module.exports = router;
