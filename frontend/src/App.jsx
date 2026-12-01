import { useEffect, useState } from "react";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import Home from "./pages/Home";
import Explore from "./pages/Explore";
import Register from "./pages/Register";
import Login from "./pages/Login";
import MyPlants from "./pages/MyPlants";
import PlantCheck from "./pages/PlantCheck";
import { getCurrentPerson } from "./services/api";
import useScrollReveal from "./components/useScrollReveal";
import "./index.css";

const routes = { home: "/", register: "/register", login: "/login",
  plants: "/plants", "plant-check": "/health-check", explore: "/explore" };

function App() {
  const [url, setUrl] = useState(() => new URL(window.location.href));
  const [user, setUser] = useState(null);
  const [checkingSession, setCheckingSession] = useState(
    () => Boolean(sessionStorage.getItem("plantCareToken"))
  );
  const route = Object.keys(routes).find((key) => routes[key] === url.pathname)
    ?? (/^\/explore\/[1-9]\d*$/.test(url.pathname) ? "explore" : undefined);
  const protectedPage = route === "plants" || route === "plant-check" || route === "explore";
  const page = protectedPage && !user ? "login" : route;

  useScrollReveal(page);

  useEffect(() => {
    const update = () => setUrl(new URL(window.location.href));
    const expire = () => setUser(null);
    window.addEventListener("popstate", update);
    window.addEventListener("plantcare:expired", expire);
    if (sessionStorage.getItem("plantCareToken")) {
      getCurrentPerson().then(setUser).catch(() => setUser(null))
        .finally(() => setCheckingSession(false));
    }
    return () => {
      window.removeEventListener("popstate", update);
      window.removeEventListener("plantcare:expired", expire);
    };
  }, []);

  function openUrl(target, scroll = true) {
    window.history.pushState(null, "", target);
    setUrl(new URL(window.location.href));
    if (scroll) window.scrollTo(0, 0);
  }

  function setPage(nextPage, plantId) {
    openUrl(routes[nextPage] + (plantId ? `?plant=${encodeURIComponent(plantId)}` : ""));
  }

  function handleLogin({ access_token, ...profile }) {
    sessionStorage.setItem("plantCareToken", access_token);
    setUser(profile);
    if (!protectedPage) setPage("plants");
  }

  function handleLogout() {
    sessionStorage.removeItem("plantCareToken");
    setUser(null);
    setPage("home");
  }

  return (
    <div className={protectedPage && user ? "app-shell workspace" : "app-shell"}>
      <a className="skip-link" href="#main">Skip to content</a>
      <Navbar page={page} setPage={setPage} user={user} onLogout={handleLogout} />
      <main id="main" tabIndex={-1} className="page-enter" key={page}>
        {protectedPage && checkingSession ? <p className="page" role="status">Restoring session…</p> : (
          <>
            {page === "home" && <Home setPage={setPage} user={user} />}
            {page === "register" && <Register setPage={setPage} onLogin={handleLogin} />}
            {page === "login" && <Login setPage={setPage} onLogin={handleLogin} />}
            {page === "explore" && <Explore url={url} openUrl={openUrl} />}
            {page === "plants" && <MyPlants setPage={setPage} />}
            {page === "plant-check" && <PlantCheck key={url.search} selectedPlantId={url.searchParams.get("plant")} />}
            {!page && <div className="page"><h1>Page not found</h1><a href="/">Return home</a></div>}
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}

export default App;
