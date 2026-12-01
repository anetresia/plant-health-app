import { useState } from "react";
import Modal from "./Modal";
import plantcareLogo from "../assets/plantcare-logo.png?no-inline";

const links = {
  home: ["/", "Home"],
  login: ["/login", "Sign in"],
  register: ["/register", "Create account"],
  plants: ["/plants", "My plants"],
  explore: ["/explore", "Explore"],
  "plant-check": ["/health-check", "Health check"],
};

export default function Navbar({ page, setPage, user, onLogout }) {
  const [signOutDialog, setSignOutDialog] = useState(null);
  const closing = signOutDialog === "cancel" || signOutDialog === "confirm";

  function finishSignOut(action) {
    setSignOutDialog(null);
    if (action === "confirm") {
      onLogout();
      requestAnimationFrame(() => document.getElementById("main")?.focus());
    }
  }

  function dismissSignOut(action) {
    if (signOutDialog !== "open") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) finishSignOut(action);
    else setSignOutDialog(action);
  }

  function finishSignOutDialog(event) {
    if (event.target !== event.currentTarget || event.animationName !== "sign-out-exit" || !closing) return;
    finishSignOut(signOutDialog);
  }

  function navigate(event, destination) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setPage(destination);
  }

  return (
    <nav className={user ? "navbar workspace-nav" : "navbar"} aria-label="Main navigation">
      <a className="logo" href="/" onClick={(event) => navigate(event, "home")}>
        <img className="brand-mark" src={plantcareLogo} alt="" width="33" height="33" /> PlantCare AI
      </a>
      <div className="nav-links">
        {(user ? ["home", "plants", "explore", "plant-check"] : ["home", "login", "register"]).map((id) => (
          <a className={id === "register" ? "nav-cta" : undefined} key={id} href={links[id][0]} aria-current={page === id ? "page" : undefined}
            onClick={(event) => navigate(event, id)}>{links[id][1]}</a>
        ))}
        {user && <button type="button" aria-haspopup="dialog" onClick={() => setSignOutDialog("open")}>Sign out</button>}
      </div>
      {user && signOutDialog && (
        <Modal title="Sign out?" titleIcon="logout"
          description="Are you sure you want to sign out of your account?"
          className={`sign-out-dialog${closing ? " is-closing" : ""}`}
          onClose={() => dismissSignOut("cancel")} onAnimationEnd={finishSignOutDialog}
          onNativeClose={() => setSignOutDialog(null)}
          busy={closing} showClose={false}>
          <div className="actions sign-out-actions">
            <button className="secondary-btn" type="button" data-dialog-initial-focus
              onClick={() => dismissSignOut("cancel")}>Cancel</button>
            <button className="primary-btn" type="button" onClick={() => dismissSignOut("confirm")}>Sign out</button>
          </div>
        </Modal>
      )}
    </nav>
  );
}
