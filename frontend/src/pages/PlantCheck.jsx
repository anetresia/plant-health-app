
import { useEffect, useRef, useState } from "react";

import {
  getPlants,
  createPlantCheck,
  analyzePlantCheck,
  getPlantChecks,
} from "../services/api";

import CommunityShare from "../components/CommunityShare";
import AnalysisResult from "../components/AnalysisResult";
import { Icon, Status } from "../components/Design";

function PlantCheck({ selectedPlantId }) {
  const [plants, setPlants] = useState([]);
  const [selectedId, setSelectedId] = useState(
    selectedPlantId ? String(selectedPlantId) : ""
  );

  const [symptoms, setSymptoms] = useState("");
  const [checkDate, setCheckDate] = useState("");

  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState("");

  const [currentCheck, setCurrentCheck] = useState(null);
  const latestSubmission = useRef(null);
  const hasRunningCheck = useRef(false);
  const [historyWarning, setHistoryWarning] = useState("");
  const [shareCheck, setShareCheck] = useState(null);
  const [sharingMessage, setSharingMessage] = useState("");
  const [history, setHistory] = useState([]);

  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  // General page errors appear near the page header.
  const [error, setError] = useState("");

  // Analysis errors appear below the Analyse button.
  const [analysisError, setAnalysisError] = useState("");

  const [symptomsError, setSymptomsError] = useState("");
  const [message, setMessage] = useState("");

  // ==========================================
  // VALIDATE SYMPTOMS
  // ==========================================

  function validateSymptoms(value) {
    const keywords = [
      "yellow", "yellowing", "browning", "brown",
      "spots", "spot", "curl", "curling", "curled",
      "wilting", "wilt", "drooping", "droop",
      "dry", "drying", "holes", "hole", "insects",
      "insect", "pests", "pest", "aphids", "fungus",
      "fungal", "mold", "mildew", "rot", "rotting",
      "black", "white", "powder", "sticky", "stunted",
      "discoloration", "discolored", "dying", "decay",
      "damaged", "damage", "blight", "lesions",
      "burnt", "burning", "leaves", "leaf", "stem",
      "roots", "root", "flowers", "flower", "fruit",
      "growth", "falling", "fallen", "pale", "mushy",
      "cracked", "cracking", "webbing", "infestation",
      "patches", "patch",
    ];

    const cleanedText = value.trim().toLowerCase();

    if (!cleanedText) {
      return "Please enter the plant symptoms.";
    }

    if (cleanedText.length < 5) {
      return (
        "Insufficient information. Please describe " +
        "the symptoms you notice on your plant."
      );
    }

    const words = cleanedText
      .replace(/[^a-zA-Z\s]/g, " ")
      .split(/\s+/)
      .filter(Boolean);

    const hasSymptom = words.some((word) =>
      keywords.includes(word)
    );

    if (!hasSymptom) {
      return (
        "Insufficient information. Please describe actual " +
        "plant symptoms, such as yellow leaves, curling leaves, " +
        "or brown spots."
      );
    }

    return "";
  }

  // ==========================================
  // LOAD PLANTS
  // ==========================================

  useEffect(() => {
    async function loadPlants() {
      try {
        const data = await getPlants();
        setPlants(data);
      } catch (err) {
        console.error(err);
        setError(err.message || "Failed to load plants.");
      }
    }

    loadPlants();
  }, []);

  // ==========================================
  // Load the selected history and refresh running checks until they settle.
  const historyIsRunning = history.some((check) => check.status === "analyzing");
  useEffect(() => {
    if (!selectedId) return;
    let live = true;
    async function loadHistory() {
      try {
        const data = await getPlantChecks(selectedId);
        if (live) {
          setHistory(data);
          setHistoryWarning("");
        }
      } catch {
        if (live) setHistoryWarning("The history could not be loaded.");
      }
    }
    if (!historyIsRunning) loadHistory();
    const interval = historyIsRunning ? setInterval(loadHistory, 2500) : null;
    return () => {
      live = false;
      clearInterval(interval);
    };
  }, [selectedId, historyIsRunning]);

  // ==========================================
  // CLEAN UP IMAGE PREVIEW
  // ==========================================

  useEffect(() => {
    return () => {
      if (imagePreview) {
        URL.revokeObjectURL(imagePreview);
      }
    };
  }, [imagePreview]);

  // ==========================================
  // CLEAR SELECTED IMAGE
  // ==========================================

  function clearSelectedImage() {
    setSelectedImage(null);
    setImagePreview("");

    const input = document.getElementById("plant-image");

    if (input) {
      input.value = "";
    }
  }

  // ==========================================
  // IMAGE SELECTION
  // ==========================================

  function selectImage(file) {

    setError("");
    setAnalysisError("");
    setMessage("");

    if (!file) {
      clearSelectedImage();
      return;
    }

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
    ];

    if (!allowedTypes.includes(file.type)) {
      clearSelectedImage();

      setAnalysisError(
        "Please select a JPG, PNG, or WebP image."
      );
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      clearSelectedImage();

      setAnalysisError("Image size must not exceed 5 MB.");
      return;
    }

    setSelectedImage(file);
    setImagePreview(URL.createObjectURL(file));
  }

  // ==========================================
  // PLANT CHANGE
  // ==========================================

  function handlePlantChange(e) {
    setSelectedId(e.target.value);
    setHistory([]);
    setSharingMessage("");
    setHistoryWarning("");

    setCurrentCheck(null);
    setSymptoms("");
    setCheckDate("");

    clearSelectedImage();

    setMessage("");
    setError("");
    setAnalysisError("");
    setSymptomsError("");
  }

  // ==========================================
  // SYMPTOMS CHANGE
  // ==========================================

  function handleSymptomsChange(e) {
    setSymptoms(e.target.value);

    setSymptomsError("");
    setError("");
    setAnalysisError("");
    setMessage("");
  }

  // ==========================================
  // SAVE PLANT CHECK
  // ==========================================

  async function refreshHistory() {
    try {
      setHistory(await getPlantChecks(selectedId));
      setHistoryWarning("");
    } catch {
      setHistoryWarning("The history could not be refreshed.");
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (hasRunningCheck.current) return;

    setError("");
    setAnalysisError("");
    setMessage("");
    setCurrentCheck(null);
    setSymptomsError("");

    if (!selectedId) {
      setError("Please select a plant.");
      return;
    }

    const validationError = validateSymptoms(symptoms);

    if (validationError) {
      setSymptomsError(validationError);
      return;
    }

    if (!checkDate) {
      setError("Please select the check date.");
      return;
    }

    try {
      hasRunningCheck.current = true;
      setLoading(true);

      // Save check details only. The image is not uploaded here.
      const key = JSON.stringify([selectedId, symptoms.trim(), checkDate]);
      if (latestSubmission.current?.key !== key) {
        latestSubmission.current = { key, id: crypto.randomUUID() };
      }
      const data = await createPlantCheck({
        request_id: latestSubmission.current.id,
        plant_id: Number(selectedId),
        symptoms: symptoms.trim(),
        check_date: checkDate,
      });

      latestSubmission.current = null;
      setCurrentCheck(data);

      setMessage(
        "Plant check saved. Upload a clear image of your selected plant to continue with AI analysis."
      );

      setSymptoms("");
      setCheckDate("");

      await refreshHistory();
    } catch (err) {
      console.error(err);
      setError(
        err.message || "Failed to save plant check."
      );
    } finally {
      hasRunningCheck.current = false;
      setLoading(false);
    }
  }

  // ==========================================
  // ANALYSE PLANT WITH AI
  // ==========================================

  async function handleAnalyze() {
    if (hasRunningCheck.current) return;
    setAnalysisError("");
    setError("");
    setMessage("");
    setSymptomsError("");

    if (!currentCheck) {
      setAnalysisError("Please save the plant check first.");
      return;
    }

    if (!selectedImage) {
      setAnalysisError(
        "Please upload an image of your selected plant before analysis."
      );
      return;
    }

    const validationError = validateSymptoms(
      currentCheck.symptoms
    );

    if (validationError) {
      setSymptomsError(validationError);
      setAnalysisError(validationError);
      return;
    }

    try {
      hasRunningCheck.current = true;
      setAnalyzing(true);

      // Backend verifies the image before generating results.
      const data = await analyzePlantCheck(
        currentCheck.id,
        selectedImage
      );

      setCurrentCheck(data);
      setMessage("Plant analysis completed successfully.");

      // Clear the image only after successful analysis.
      clearSelectedImage();

      await refreshHistory();
    } catch (err) {
      console.error("Plant analysis error:", err);

      await refreshHistory();
      // Keep the selected image so the user can retry.
      setAnalysisError(
        err.message || "Failed to analyze plant."
      );
    } finally {
      hasRunningCheck.current = false;
      setAnalyzing(false);
    }
  }

  // ==========================================
  // FIND SELECTED PLANT
  // ==========================================

  const selectedPlant = plants.find(
    (plant) => plant.id === Number(selectedId)
  );

  // ==========================================
  // UI
  // ==========================================

  return (
    <div className="page check-page">
      <header className="page-header"><div><p className="eyebrow">YOUR JOURNAL</p>
        <h1>Plant health check</h1><p>Record what you see, then add a photo for a care assessment.</p>
      </div></header>
      {error && <p className="error-message" role="alert">{error}</p>}
      {sharingMessage && <p className="success-message" role="status">{sharingMessage}</p>}
      {message && <p className="success-message" role="status">{message}</p>}
      <div className="check-layout">
        <div className="check-work">
          <section className="form-card">
            <div className="section-label"><span className="feature-icon"><Icon name="journal" /></span>
              <div><h2>Check details</h2><p>Choose a plant and describe any visible changes.</p></div></div>
            <form className="stack" onSubmit={handleSubmit}>
              <label htmlFor="plant-select">Plant</label>
              <select id="plant-select" value={selectedId} onChange={handlePlantChange} required disabled={loading || analyzing}>
                <option value="">Select a plant</option>
                {plants.map((plant) => <option key={plant.id} value={plant.id}>{plant.name}</option>)}
              </select>
              {selectedPlant && <p className="inline-meta">{selectedPlant.plant_type}{selectedPlant.location && <> / <Icon name="pin" size={15} />{selectedPlant.location}</>}</p>}
              <label htmlFor="plant-symptoms">Symptoms</label>
              <textarea id="plant-symptoms" maxLength={2000} rows={4} value={symptoms} onChange={handleSymptomsChange}
                placeholder="Example: Lower leaves are turning yellow and curling." required disabled={loading || analyzing}
                aria-invalid={Boolean(symptomsError)} aria-describedby={symptomsError ? "symptoms-error" : undefined} />
              {symptomsError && <p id="symptoms-error" className="field-error" role="alert">{symptomsError}</p>}
              <label htmlFor="check-date">Check date</label>
              <input id="check-date" type="date" value={checkDate} onChange={(event) => setCheckDate(event.target.value)}
                required disabled={loading || analyzing} />
              <button className="primary-btn" type="submit" disabled={loading || analyzing}>
                {loading ? "Saving..." : "Save plant check"} <Icon name="arrow" size={17} />
              </button>
            </form>
          </section>
          {currentCheck && <section className="form-card active-assessment">
            <div className="section-label"><span className="feature-icon"><Icon name="camera" /></span><div>
              <h2>Photo assessment</h2><p>{currentCheck.check_date} / {currentCheck.symptoms}</p>
            </div></div>
            <Status status={analyzing ? "analyzing" : (history.find((check) => check.id === currentCheck.id)?.status ?? currentCheck.status)} />
            {!currentCheck.ai_result && <>
              <div className="photo-upload" aria-busy={analyzing}>
                <label className="drop-zone" htmlFor="plant-image"
                  onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
                    event.preventDefault();
                    if (!analyzing && !loading && event.dataTransfer.files.length) selectImage(event.dataTransfer.files[0]);
                  }}>
                  <span className="feature-icon"><Icon name="camera" /></span>
                  <strong>{imagePreview ? "Replace photo" : "Choose or drop a plant photo"}</strong>
                  <span>JPG, PNG, or WebP, up to 5 MB</span>
                  <input id="plant-image" type="file" accept="image/jpeg,image/png,image/webp"
                    onChange={(event) => selectImage(event.target.files?.[0])} disabled={loading || analyzing}
                    aria-describedby="photo-guide" className="sr-only" />
                </label>
                <p id="photo-guide">Google Gemini receives the photo to generate this assessment.</p>
                {imagePreview && <figure className="photo-preview"><img src={imagePreview} alt="Selected plant preview" />
                  <figcaption>{selectedImage.name}</figcaption><button className="text-btn" type="button"
                    disabled={analyzing || loading} onClick={clearSelectedImage}>Remove photo</button></figure>}
              </div>
              {analysisError && <p className="error-message" role="alert">{analysisError}</p>}
              {analyzing && <div className="analysis-progress" role="status"><span className="progress-track" />
                <strong>Analyzing your photo</strong><p>Checking the image and preparing care suggestions.</p></div>}
              <button className="primary-btn" type="button" onClick={handleAnalyze} disabled={analyzing || loading || !selectedImage}>
                {analyzing ? "Analyzing..." : analysisError && selectedImage ? "Retry analysis" : "Analyze photo"}
              </button>
            </>}
            <AnalysisResult result={currentCheck.ai_result} />
          </section>}
        </div>
        <aside className="form-card check-history" aria-labelledby="history-title">
          <div className="section-label"><span className="feature-icon"><Icon name="history" /></span><div>
            <h2 id="history-title">Check history</h2><p>Past observations and unfinished checks.</p>
          </div></div>
          {historyWarning && <p className="error-message" role="alert">{historyWarning} <button className="text-btn" onClick={refreshHistory}>Retry</button></p>}
          {!history.length && !historyWarning && <div className="history-empty"><p>{selectedId ? "No saved checks yet." : "Select a plant to see its checks."}</p></div>}
          {history.map((check) => <details className="history-card" key={check.id}>
            <summary><span><time dateTime={check.check_date}>{check.check_date}</time><span className="history-preview">{check.symptoms}</span></span><Status status={check.status} /></summary>
            <div className="history-details">
              <p>{check.symptoms}</p>
              {!check.ai_result && check.status !== "analyzing" && <button type="button" className="secondary-btn"
                disabled={analyzing || loading} onClick={(event) => {
                  event.currentTarget.closest("details").open = false;
                  setCurrentCheck(check);
                  setAnalysisError("");
                  requestAnimationFrame(() => document.getElementById("plant-image")?.focus());
                }}>Resume analysis</button>}
              <AnalysisResult result={check.ai_result} />
              {check.ai_result && check.status === "completed" && (
                <button type="button" className="secondary-btn" onClick={() => setShareCheck(check)}>
                  {check.community_shared ? "Unshare assessment" : "Share with community"}
                </button>
              )}
            </div>
          </details>)}
        </aside>
      </div>
      {shareCheck && selectedPlant && <CommunityShare check={shareCheck} plantName={selectedPlant.name}
        onClose={() => setShareCheck(null)} onChange={(checkId, published) => {
          setHistory((entries) => entries.map((entry) => entry.id === checkId ? { ...entry, community_shared: published } : entry));
          setSharingMessage(published ? "Assessment published to Explore." : "Assessment removed from Explore.");
          refreshHistory();
        }} />}
    </div>
  );
}

export default PlantCheck;
