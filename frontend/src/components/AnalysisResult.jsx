import { Icon } from "./Design";

export default function AnalysisResult({ result }) {
  if (!result) return null;
  let report = result;
  if (typeof result === "string") {
    try { report = JSON.parse(result); } catch {
      return <p className="notice">This assessment uses an older format. Start a new check for an updated report.</p>;
    }
  }
  if (!report || typeof report !== "object" || Array.isArray(report)) return null;
  return <article className="ai-result">
    <div className="eyebrow"><Icon name="leaf" size={16} /> POSSIBLE ISSUE</div>
    <h3>{report.possible_issue || "Assessment summary"}</h3>
    {report.explanation && <p>{report.explanation}</p>}
    {!!report.care_suggestions?.length && Array.isArray(report.care_suggestions) &&
      <section><h4>Next care steps</h4><ol>{report.care_suggestions.map((item, index) => <li key={index}>{item}</li>)}</ol></section>}
    {typeof report.expert_advice_needed === "boolean" && <p className="result-note">
      {report.expert_advice_needed ? "Expert agricultural advice is recommended." : "Keep monitoring your plant. Seek expert advice if symptoms persist or worsen."}
    </p>}
  </article>;
}
