import { useEffect, useState } from "react";
import { addPlant, deletePlant, editPlant, getPlantChecks, getPlants } from "../services/api";
import { Icon, Status } from "../components/Design";
import Modal from "../components/Modal";
import AnalysisResult from "../components/AnalysisResult";

function PlantCard({ plant, setPage, openPanel }) {
  const [expanded, setExpanded] = useState(false);
  const [latest, setLatest] = useState({ state: "idle" });

  async function loadLatest() {
    setLatest({ state: "loading" });
    try { setLatest({ state: "ready", check: (await getPlantChecks(plant.id))[0] }); }
    catch (error) { setLatest({ state: "error", message: error.message }); }
  }

  function toggleLatest() {
    setExpanded(!expanded);
    if (!expanded && latest.state === "idle") loadLatest();
  }

  return <article className="plant-card">
    <div className="plant-card-top"><span className="feature-icon"><Icon name="leaf" /></span>
      <button className="text-btn" type="button" onClick={() => openPanel({ kind: "edit", plant })}>Edit<span className="sr-only"> {plant.name}</span></button>
    </div>
    <div className="plant-info">
      <h2>{plant.name}</h2><p>{plant.plant_type}</p>
      {plant.location && <p className="plant-location"><Icon name="pin" size={16} />{plant.location}</p>}
    </div>
    <div className="plant-card-actions">
      <button className="secondary-btn" onClick={() => setPage("plant-check", plant.id)}>Health check <Icon name="arrow" size={16} /></button>
      <button className="text-btn" onClick={toggleLatest} aria-expanded={expanded}>Latest check</button>
    </div>
    {expanded && <div className="latest-check-box">
      {latest.state === "loading" && <p role="status">Loading latest check...</p>}
      {latest.state === "error" && <><p role="alert">{latest.message}</p><button className="text-btn" onClick={loadLatest}>Retry</button></>}
      {latest.state === "ready" && (latest.check ? <>
        <div className="split"><time dateTime={latest.check.check_date}>{latest.check.check_date}</time><Status status={latest.check.status} /></div>
        <p>{latest.check.symptoms}</p><AnalysisResult result={latest.check.ai_result} />
      </> : <p>No health checks yet.</p>)}
    </div>}
  </article>;
}

export default function MyPlants({ setPage }) {
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState({ state: "loading", plants: [] });
  const [revision, setRevision] = useState(0);
  const [panel, setPanel] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  useEffect(() => {
    let active = true;
    getPlants(search).then((plants) => {
      if (active) setQuery({ state: "ready", plants });
    }).catch((failure) => {
      if (active) setQuery({ state: "error", message: failure.message, plants: [] });
    });
    return () => { active = false; };
  }, [search, revision]);

  function openPanel(next) {
    setError("");
    setPanel(next);
  }

  async function save(event) {
    event.preventDefault();
    if (busy) return;
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    try {
      if (panel.kind === "delete") await deletePlant(panel.plant.id);
      else if (panel.kind === "edit") await editPlant(panel.plant.id, { ...data, location: data.location || null });
      else await addPlant(data);
      setFeedback({ add: "Plant added.", edit: "Plant updated.", delete: "Plant deleted." }[panel.kind]);
      setPanel(null);
      setRevision((value) => value + 1);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  return <div className="page collection-page">
    <header className="page-header">
      <div><p className="eyebrow">YOUR JOURNAL</p><h1>My plants</h1>
        <p>Manage your collection and keep track of how each plant is doing.</p></div>
      <button className="primary-btn" onClick={() => openPanel({ kind: "add" })}><Icon name="plus" size={18} /> Add plant</button>
    </header>
    {feedback && <p className="success-message" role="status">{feedback}</p>}
    <div className="collection-toolbar">
      <label className="search-field"><Icon name="search" size={18} /><span className="sr-only">Search plants</span>
        <input type="search" placeholder="Search plants" value={search} onChange={(event) => {
          setSearch(event.target.value); setQuery({ state: "loading", plants: [] });
        }} />
      </label>
      {query.state === "ready" && <span role="status">{query.plants.length} {query.plants.length === 1 ? "plant" : "plants"}</span>}
    </div>
    {query.state === "loading" && <div className="plant-grid" role="status" aria-label="Loading plants">
      {[0, 1, 2].map((index) => <div className="skeleton" aria-hidden="true" key={index} />)}
    </div>}
    {query.state === "error" && <div className="error-message" role="alert">{query.message} <button className="text-btn" onClick={() => {
      setQuery({ state: "loading", plants: [] }); setRevision((value) => value + 1);
    }}>Retry</button></div>}
    {query.state === "ready" && !query.plants.length && <div className="empty-state">
      <span className="feature-icon"><Icon name={search ? "search" : "leaf"} /></span>
      <h2>{search ? "No matching plants" : "Your collection starts here"}</h2>
      <p>{search ? "Try a different plant name, type, or location." : "Add a plant to begin its care journal."}</p>
      {!search && <button className="primary-btn" onClick={() => openPanel({ kind: "add" })}>Add your first plant</button>}
    </div>}
    <div className="plant-grid">{query.plants.map((plant) => <PlantCard key={plant.id} plant={plant} setPage={setPage} openPanel={openPanel} />)}</div>
    {panel && <Modal title={{ add: "Add a plant", edit: "Edit plant", delete: "Delete plant?" }[panel.kind]}
      panel={panel.kind !== "delete"} busy={busy} onClose={() => setPanel(null)}>
      <form className="stack" onSubmit={save} aria-busy={busy}>
        {panel.kind === "delete" ? <p>This deletes <strong>{panel.plant.name}</strong> and its health checks.</p> : <>
          <label>Plant name<input name="name" required maxLength={100} defaultValue={panel.plant?.name} /></label>
          <label>Plant type<input name="plant_type" required maxLength={100} defaultValue={panel.plant?.plant_type} /></label>
          <label>Location <span className="muted">(optional)</span><input name="location" maxLength={255} defaultValue={panel.plant?.location} /></label>
        </>}
        {error && <p className="error-message" role="alert">{error}</p>}
        <div className="actions">
          <button className={panel.kind === "delete" ? "delete-btn" : "primary-btn"} type="submit" disabled={busy}>
            {busy ? "Working..." : { add: "Add plant", edit: "Save changes", delete: "Delete plant" }[panel.kind]}
          </button>
          <button className="secondary-btn" type="button" disabled={busy} onClick={() => setPanel(null)}>Cancel</button>
        </div>
        {panel.kind === "edit" && <div className="danger-zone"><button className="text-btn danger-text" type="button" disabled={busy}
          onClick={() => openPanel({ kind: "delete", plant: panel.plant })}>Delete plant</button></div>}
      </form>
    </Modal>}
  </div>;
}
