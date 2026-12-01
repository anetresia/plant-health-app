import { BotanicalPhoto, Icon } from "./Design";
import { useId, useState } from "react";
import { createPerson, verifyPerson } from "../services/api";

function PasswordField({ label, ...inputProps }) {
  const id = useId();
  const [visible, setVisible] = useState(false);

  return (
    <div className="password-field">
      <label htmlFor={id}>{label}</label>
      <div className="password-control">
        <input {...inputProps} id={id} type={visible ? "text" : "password"} />
        <button type="button" className="password-toggle"
          aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
          aria-controls={id} onClick={() => setVisible((shown) => !shown)}>
          <Icon name={visible ? "eye-off" : "eye"} size={19} />
        </button>
      </div>
    </div>
  );
}

export default function AccountForm({ register = false, onLogin, setPage }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    const email = fields.get("email").trim();
    const password = fields.get("password");
    setPending(true);
    setError("");
    try {
      if (register) await createPerson(fields.get("name").trim(), email, password);
      onLogin(await verifyPerson(email, password));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-card" aria-labelledby="account-title">
        <span className="feature-icon"><Icon name="leaf" /></span>
        <h1 id="account-title">{register ? "Start your plant journal" : "Welcome back"}</h1>
        <p>{register ? "Save your plants and keep a record of how they’re doing." : "Sign in to open your plant journal."}</p>
        <form onSubmit={submit} aria-busy={pending}>
          {register && <label>Name<input name="name" autoComplete="name" maxLength={100} required /></label>}
          <label>Email<input name="email" type="email" autoComplete="email" maxLength={255} required /></label>
          <PasswordField label="Password" name="password" minLength={12} maxLength={128}
            autoComplete={register ? "new-password" : "current-password"}
            aria-describedby={register ? "password-guide" : undefined} required />
          {register && <small id="password-guide">Use at least 12 characters.</small>}
          {error && <p className="error-message" role="alert">{error}</p>}
          <button className="primary-btn" type="submit" disabled={pending}>
            {pending ? "Please wait…" : register ? "Create account" : "Sign in"}
          </button>
        </form>
        <div className="auth-switch">
          <button type="button" className="secondary-btn" onClick={() => setPage(register ? "login" : "register")}>
            {register ? "Sign in instead" : "Create an account"}
          </button>
        </div>
      </section>
      <div className="auth-photo"><BotanicalPhoto /></div>
    </div>
  );
}
