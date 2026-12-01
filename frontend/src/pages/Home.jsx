import { BotanicalPhoto, Icon } from "../components/Design";

const features = [
  ["leaf", "A home for your plants", "Keep names, varieties, and growing locations together in one searchable collection."],
  ["camera", "Clarity from a photo", "Pair a clear photo with what you notice and get practical care suggestions."],
  ["history", "A record of what changed", "Return to unfinished checks and see past assessments for each plant."],
];

export default function Home({ setPage, user }) {
  return (
    <div className="home-page">
      <section className="editorial-hero">
        <div className="hero-copy">
          <div className="eyebrow"><Icon name="leaf" size={16} /> THE PLANT JOURNAL</div>
          <h1>Know your plants.<br /><em>Help them thrive.</em></h1>
          <p>A personal journal for your plants, with photo-assisted health checks for the days when something looks off.</p>
          <div className="actions">
            <button className="primary-btn" onClick={() => setPage(user ? "plant-check" : "register")}>
              {user ? "Start a health check" : "Start your journal"} <Icon name="arrow" size={17} />
            </button>
            <a className="text-btn" href="#how-it-works">How it works</a>
          </div>
        </div>
        <figure className="hero-photo"><BotanicalPhoto eager /><figcaption>Monstera deliciosa</figcaption></figure>
      </section>
      <section className="features-section" aria-labelledby="feature-title">
        <header className="section-heading"><h2 id="feature-title">A little more confidence in every leaf.</h2></header>
        <div className="feature-grid">
          {features.map(([icon, title, detail]) => <article className="feature-card" key={title}>
            <span className="feature-icon"><Icon name={icon} /></span><h3>{title}</h3><p>{detail}</p>
          </article>)}
        </div>
      </section>
      <section className="how-section" id="how-it-works">
        <h2>How a health check works</h2>
        <ol className="steps-grid">
          <li className="step-card"><strong>Choose a plant</strong><p>Open a plant from your journal.</p></li>
          <li className="step-card"><strong>Record symptoms</strong><p>Write down what changed and save the date.</p></li>
          <li className="step-card"><strong>Add a photo</strong><p>Get a possible explanation and next care steps.</p></li>
        </ol>
      </section>
    </div>
  );
}
