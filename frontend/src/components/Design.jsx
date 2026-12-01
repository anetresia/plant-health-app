import heroPlant from "../assets/hero-plant.png?no-inline";
import heroPlantSmall from "../assets/hero-plant-small.png?no-inline";

const icons = {
  logout: "M11 4H5v16h6m4-12 4 4-4 4m4-4H9",
  eye: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Zm13 0a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z",
  "eye-off": "m3 3 18 18M10 6.2a11 11 0 0 1 2-.2c6.5 0 10 6 10 6a16 16 0 0 1-3 3.3m-2.4 1.8A11 11 0 0 1 12 18c-6.5 0-10-6-10-6a16 16 0 0 1 4-4.1M9.9 9.9a3 3 0 0 0 4.2 4.2",
  leaf: "M20 4C11 4 5 8 5 14a5 5 0 0 0 5 5c6 0 10-6 10-15ZM4 20l10-10",
  plus: "M12 5v14M5 12h14",
  arrow: "M4 12h15m-5-5 5 5-5 5",
  search: "M21 21l-4.3-4.3M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z",
  close: "m6 6 12 12M18 6 6 18",
  camera: "M4 7h4l2-3h4l2 3h4v13H4zM15 13a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  journal: "M6 3h13v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm-2 15h15M8 8h7m-7 4h7",
  history: "M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2",
  pin: "M20 10c0 6-8 11-8 11s-8-5-8-11a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
};

export function Icon({ name, size = 20 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"
    aria-hidden="true"><path d={icons[name]} /></svg>;
}

const statuses = {
  awaiting: "Awaiting Analysis", analyzing: "Analyzing", completed: "Completed", failed: "Failed",
};

export function Status({ status }) {
  return <span className={`status-badge status-badge--${status}`}>{statuses[status] ?? statuses.awaiting}</span>;
}

export function BotanicalPhoto({ className = "", eager = false }) {
  return <img className={className} src={heroPlant}
    srcSet={`${heroPlantSmall} 450w, ${heroPlant} 900w`}
    sizes="(max-width: 680px) calc(100vw - 30px), (max-width: 1268px) 48vw, 595px"
    width="900" height="1125"
    alt="" decoding="async" loading={eager ? "eager" : "lazy"} fetchPriority={eager ? "high" : "auto"} />;
}
