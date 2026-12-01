import { useEffect, useState } from "react";
import AnalysisResult from "./AnalysisResult";
import Modal from "./Modal";
import { publishCommunityAssessment, unpublishCommunityAssessment } from "../services/api";

export default function CommunityShare({ check, plantName, onClose, onChange }) {
  const [photoAllowed, setPhotoAllowed] = useState(false);
  const [photo, setPhoto] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const alreadyShared = check.community_shared;
  const preview = { plant_name: plantName, symptoms: check.symptoms, check_date: check.check_date,
    assessment: check.ai_result };

  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  function changePhoto(file) {
    setConfirmed(false);
    setError("");
    setPhoto(null);
    setPreviewUrl("");
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024) {
      setError("Choose a JPEG, PNG, or WebP photo up to 5 MB.");
      return;
    }
    setPhoto(file);
    setPreviewUrl(URL.createObjectURL(file));
  }

  async function submit(event) {
    event.preventDefault();
    if (busy || (!alreadyShared && (!confirmed || (photoAllowed && !photo)))) return;
    setBusy(true);
    setError("");
    try {
      if (alreadyShared) await unpublishCommunityAssessment(check.id);
      else await publishCommunityAssessment(check.id, preview, photoAllowed ? photo : null);
      onChange(check.id, !alreadyShared);
      onClose();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <Modal title={alreadyShared ? "Unshare assessment?" : "Share with community"}
    titleIcon="leaf" className="community-dialog" busy={busy} onClose={onClose}
    description={alreadyShared ? "This removes the assessment and photo from Explore."
      : "Review what other signed-in users will see. Check that the text and photo contain no personal information."}>
    <form className="stack community-share-form" onSubmit={submit} aria-busy={busy}>
      {!alreadyShared && <>
        <section className="community-preview" aria-label="Community preview">
          <h3>{plantName}</h3><time dateTime={check.check_date}>{check.check_date}</time>
          <p><strong>Reported symptoms</strong></p><p>{check.symptoms}</p>
          <AnalysisResult result={check.ai_result} />
        </section>
        <label className="community-checkbox"><input type="checkbox" checked={photoAllowed} disabled={busy}
          onChange={(event) => { setPhotoAllowed(event.target.checked); changePhoto(null); }} /> Also share a photo</label>
        {photoAllowed && <div className="stack">
          <label>Community photo <input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy}
            onChange={(event) => changePhoto(event.target.files?.[0])} /></label>
          <small>Choose a still image up to 5 MB. We resize it and remove its metadata.</small>
          {previewUrl && <img className="community-photo-preview" src={previewUrl} alt="Photo selected for the community" />}
        </div>}
        <label className="community-checkbox"><input type="checkbox" checked={confirmed} disabled={busy}
          onChange={(event) => setConfirmed(event.target.checked)} /> I approve sharing this preview in Explore</label>
      </>}
      {error && <p role="alert" className="error-message">{error}</p>}
      <div className="actions">
        <button type="button" className="secondary-btn" onClick={onClose} disabled={busy} data-dialog-initial-focus>Cancel</button>
        <button type="submit" className="primary-btn" disabled={busy || (!alreadyShared && (!confirmed || (photoAllowed && !photo)))}>
          {busy ? "Saving..." : alreadyShared ? "Unshare assessment" : "Publish assessment"}
        </button>
      </div>
    </form>
  </Modal>;
}
