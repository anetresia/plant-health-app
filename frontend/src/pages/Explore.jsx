import { useEffect, useRef, useState } from "react";
import AnalysisResult from "../components/AnalysisResult";
import CommunityPhoto from "../components/CommunityPhoto";
import { Icon } from "../components/Design";
import { getCommunityAssessment, getCommunityAssessments } from "../services/api";

const EMPTY = { q: "", from_date: "", to_date: "" };

function ExploreResults({ filters, openDetail }) {
  const [state, setState] = useState({ items: [], cursor: null, pending: true, error: "" });
  const [revision, setRevision] = useState(0);
  const collection = useRef(null);
  const firstPage = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    firstPage.current = controller;
    getCommunityAssessments(Object.fromEntries(new URLSearchParams(filters)), controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ items: data.items, cursor: data.next_cursor, pending: false, error: "" });
      }).catch((error) => {
        if (!controller.signal.aborted) setState({ items: [], cursor: null, pending: false, error: error.message });
      });
    return () => controller.abort();
  }, [filters, revision]);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("botanical-reveal");
        observer.unobserve(entry.target);
      }
    }, { threshold: 0.12 });
    collection.current?.querySelectorAll(".explore-card:not(.botanical-reveal)").forEach((card, index) => {
      card.style.setProperty("--reveal-delay", `${(index % 3) * 55}ms`);
      observer.observe(card);
    });
    return () => observer.disconnect();
  }, [state.items]);

  async function loadMore() {
    if (!state.cursor || state.pending) return;
    const controller = firstPage.current;
    setState((previous) => ({ ...previous, pending: true, error: "" }));
    try {
      const query = new URLSearchParams(filters);
      query.set("cursor", state.cursor);
      const data = await getCommunityAssessments(query, controller.signal);
      if (!controller.signal.aborted) setState((previous) => {
        const next = new Map(previous.items.map((item) => [item.id, item]));
        for (const item of data.items) next.set(item.id, item);
        return { items: [...next.values()], cursor: data.next_cursor, pending: false, error: "" };
      });
    } catch (error) {
      if (!controller.signal.aborted) setState((previous) => ({ ...previous, pending: false, error: error.message }));
    }
  }

  return <>
    {state.error && <p className="error-message" role="alert">{state.error} <button className="text-btn" onClick={() => {
      if (state.cursor) loadMore();
      else {
        setState((previous) => ({ ...previous, pending: true, error: "" }));
        setRevision((value) => value + 1);
      }
    }}>Retry</button></p>}
    {!state.items.length && state.pending && <div className="explore-grid" role="status" aria-label="Loading assessments">
      {[0, 1, 2].map((index) => <div key={index} className="skeleton" aria-hidden="true" />)}
    </div>}
    {!state.items.length && !state.pending && !state.error && <section className="empty-state">
      <span className="feature-icon"><Icon name={filters ? "search" : "leaf"} /></span>
      <h2>{filters ? "No matching assessments" : "No community assessments yet"}</h2>
      <p>{filters ? "Try a different search term or date range." : "Completed assessments appear here after someone chooses to share them."}</p>
    </section>}
    <div className="explore-grid" ref={collection}>
      {state.items.map((item) => <article className="explore-card" key={item.id}>
        <CommunityPhoto id={item.id} available={item.has_image} name={item.plant_name} />
        <div className="explore-card-content">
          <time dateTime={item.check_date}>{item.check_date}</time>
          <h2>{item.plant_name}</h2>
          <p className="community-issue">{item.possible_issue}</p>
          <p>{item.description}</p>
          <a className="secondary-btn" href={`/explore/${item.id}${filters ? "?" + filters : ""}`}
            onClick={(event) => openDetail(event, item.id)}>View details <span className="sr-only">for {item.plant_name}</span><Icon name="arrow" size={16} /></a>
        </div>
      </article>)}
    </div>
    {state.cursor && <div className="explore-more">
      <button className="secondary-btn" type="button" disabled={state.pending} onClick={loadMore}>
        {state.pending ? "Loading..." : "Load more"}
      </button>
    </div>}
  </>;
}

function ExploreDetail({ id, returnHref, navigate }) {
  const [state, setState] = useState({ pending: true, detail: null, error: "" });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getCommunityAssessment(id, controller.signal).then((detail) => {
      if (!controller.signal.aborted) setState({ pending: false, detail, error: "" });
    }).catch((error) => {
      if (!controller.signal.aborted) setState({ pending: false, detail: null, error: error.message });
    });
    return () => controller.abort();
  }, [id, revision]);
  const detail = state.detail;
  return <div className="page explore-detail">
    <a className="text-btn explore-back" href={returnHref} onClick={(event) => navigate(event, returnHref)}>Back to Explore</a>
    {state.pending && <div className="skeleton" role="status" aria-label="Loading assessment" />}
    {state.error && <p className="error-message" role="alert">{state.error} <button className="text-btn" onClick={() => {
      setState({ pending: true, detail: null, error: "" });
      setRevision((value) => value + 1);
    }}>Retry loading</button></p>}
    {detail && <>
      <header className="page-header"><div><p className="eyebrow">COMMUNITY ASSESSMENT</p>
        <h1>{detail.plant_name}</h1><p>Assessed on <time dateTime={detail.check_date}>{detail.check_date}</time></p>
      </div></header>
      <div className={`explore-detail-layout${detail.has_image ? " has-photo" : ""}`}>
        <section className="form-card"><h2>Reported symptoms</h2><p>{detail.symptoms}</p>
          <AnalysisResult result={detail.assessment} />
          <p className="muted">Google Gemini provides educational care suggestions. Results may be incomplete or inaccurate.</p>
        </section>
        {detail.has_image && <CommunityPhoto id={detail.id} available name={detail.plant_name} />}
      </div>
    </>}
  </div>;
}

function ExploreSearch({ active, onFilter }) {
  const [draft, setDraft] = useState(active);
  const setField = (event) => setDraft({ ...draft, [event.target.name]: event.target.value });
  return <form className="explore-search" role="search" aria-label="Search community assessments" onSubmit={(event) => {
    event.preventDefault();
    onFilter(draft);
  }}>
    <label htmlFor="explore-query">Search assessments</label>
    <div className="explore-search-row">
      <div className="search-field"><Icon name="search" size={18} />
        <input id="explore-query" name="q" type="search" value={draft.q} onChange={setField}
          maxLength={120} placeholder="Plant, issue, or symptom" />
      </div>
      <button className="primary-btn" type="submit">Search</button>
      <button className="text-btn" type="button" onClick={() => { setDraft(EMPTY); onFilter(EMPTY); }}>Clear search</button>
    </div>
    <div className="explore-date-row">
      <label>From <input aria-label="Assessment date from" type="date" name="from_date" value={draft.from_date} onChange={setField} max={draft.to_date || undefined} /></label>
      <label>To <input aria-label="Assessment date to" type="date" name="to_date" value={draft.to_date} onChange={setField} min={draft.from_date || undefined} /></label>
    </div>
  </form>;
}

export default function Explore({ url, openUrl }) {
  const detailId = url.pathname.match(/^\/explore\/([1-9]\d*)$/)?.[1];
  const active = Object.fromEntries(Object.keys(EMPTY).map((key) => [key, url.searchParams.get(key) ?? ""]));
  const filters = new URLSearchParams(Object.entries(active).filter(([, value]) => value)).toString();
  const returnHref = `/explore${filters ? "?" + filters : ""}`;

  function navigate(event, href) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openUrl(href);
  }

  if (detailId) return <ExploreDetail key={detailId} id={detailId} returnHref={returnHref} navigate={navigate} />;

  return <div className="page explore-page">
    <header className="explore-hero">
      <span className="feature-icon"><Icon name="leaf" /></span>
      <div><p className="eyebrow">THE COMMUNITY JOURNAL</p><h1>Explore plant care</h1>
        <p>See what other plant keepers noticed, what Gemini suggested, and what care steps they can try next.</p></div>
    </header>
    <ExploreSearch key={filters} active={active} onFilter={(draft) => {
      const params = new URLSearchParams(Object.entries({ ...draft, q: draft.q.trim() }).filter(([, value]) => value));
      const target = `/explore${params.size ? "?" + params : ""}`;
      if (target !== returnHref) openUrl(target, false);
    }} />
    <ExploreResults key={filters} filters={filters} openDetail={(event, id) =>
      navigate(event, `/explore/${id}${filters ? "?" + filters : ""}`)} />
  </div>;
}
