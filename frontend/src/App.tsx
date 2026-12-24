import type { ReactNode } from "react";
import { NavLink, Route, Routes } from "react-router";
import { isAdmin, keycloak } from "./auth";
import { AdminPage } from "./pages/AdminPage";
import { ChallengesPage } from "./pages/ChallengesPage";
import { ScoreboardPage } from "./pages/ScoreboardPage";
import { TeamPage } from "./pages/TeamPage";

function Private({ children }: { children: ReactNode }) {
  if (keycloak.authenticated) return children;
  return (
    <div className="card mx-auto mt-16 max-w-md text-center">
      <p className="mb-4">Log in or create an account to play.</p>
      <button onClick={() => keycloak.login()}>Log in</button>{" "}
      <button onClick={() => keycloak.register()}>Register</button>
    </div>
  );
}

function Tab({ to, children }: { to: string; children: ReactNode }) {
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) => (isActive ? "text-emerald-400" : "hover:text-white")}
    >
      {children}
    </NavLink>
  );
}

export function App() {
  return (
    <>
      <header className="border-b border-slate-800">
        <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-6 px-4 py-3">
          <strong className="text-white">CTF Platform</strong>
          <Tab to="/">Challenges</Tab>
          <Tab to="/scoreboard">Scoreboard</Tab>
          <Tab to="/team">Team</Tab>
          {isAdmin() && <Tab to="/admin">Admin</Tab>}
          {keycloak.authenticated && (
            <span className="ml-auto flex items-center gap-3">
              {keycloak.tokenParsed?.preferred_username}
              <button
                onClick={() => keycloak.logout({ redirectUri: `${window.location.origin}/` })}
              >
                Log out
              </button>
            </span>
          )}
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Routes>
          <Route path="/" element={<Private><ChallengesPage /></Private>} />
          <Route path="/scoreboard" element={<ScoreboardPage />} />
          <Route path="/team" element={<Private><TeamPage /></Private>} />
          <Route path="/admin" element={<Private><AdminPage /></Private>} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}
