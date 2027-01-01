import type { ReactNode } from "react";
import { NavLink, Route, Routes } from "react-router";
import { isAdmin, keycloak } from "./auth";
import { CATEGORIES } from "./categories";
import { MatrixRain } from "./components/MatrixRain";
import { Glitch, Typewriter } from "./components/ui";
import { AdminPage } from "./pages/AdminPage";
import { ChallengesPage } from "./pages/ChallengesPage";
import { ScoreboardPage } from "./pages/ScoreboardPage";
import { TeamPage } from "./pages/TeamPage";

function Landing() {
  return (
    <div className="mx-auto max-w-3xl py-8 text-center sm:py-16">
      <h1 className="animate-rise mb-6 text-4xl! leading-tight sm:text-6xl!">
        <Glitch>Capture the flag</Glitch>
      </h1>
      <p className="animate-rise mb-8 text-muted">
        Real vulnerabilities, private targets, one live scoreboard.
      </p>
      <div className="card animate-rise mb-8">
        <Typewriter
          lines={["$ ./connect --target ctf", "[+] isolated sandbox ready", "[+] waiting for a hacker..."]}
        />
      </div>
      <div className="animate-rise mb-12 flex flex-wrap justify-center gap-3">
        <button className="btn" onClick={() => keycloak.login()}>
          Log in
        </button>
        <button className="btn-ghost" onClick={() => keycloak.register()}>
          Create an account
        </button>
      </div>
      <ul className="flex flex-wrap justify-center gap-3">
        {Object.entries(CATEGORIES)
          .filter(([name]) => name !== "misc")
          .map(([name, { label, icon }], i) => (
            <li
              key={name}
              data-category={name}
              className="card animate-rise px-4! py-3!"
              style={{ animationDelay: `${200 + i * 80}ms` }}
            >
              <span aria-hidden className="accent mr-2">
                {icon}
              </span>
              {label}
            </li>
          ))}
      </ul>
    </div>
  );
}

const Private = ({ children }: { children: ReactNode }) =>
  keycloak.authenticated ? children : <Landing />;

function Tab({ to, children }: { to: string; children: ReactNode }) {
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) =>
        `border-b-2 py-1 transition ${
          isActive ? "border-neon text-neon" : "border-transparent hover:border-line hover:text-white"
        }`
      }
    >
      {children}
    </NavLink>
  );
}

export function App() {
  return (
    <>
      <MatrixRain />
      <header className="sticky top-0 z-10 border-b border-line bg-void/85 backdrop-blur-md">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <strong className="font-display text-lg tracking-widest text-white">
            CTF<span className="text-neon">_</span>
            <span className="animate-blink text-neon">▊</span>
          </strong>
          <Tab to="/">Challenges</Tab>
          <Tab to="/scoreboard">Scoreboard</Tab>
          <Tab to="/team">Team</Tab>
          {isAdmin() && <Tab to="/admin">Admin</Tab>}
          {keycloak.authenticated && (
            <span className="ml-auto flex items-center gap-3 text-sm">
              <span className="text-muted">@{keycloak.tokenParsed?.preferred_username}</span>
              <button
                className="btn-ghost"
                onClick={() => keycloak.logout({ redirectUri: `${window.location.origin}/` })}
              >
                Log out
              </button>
            </span>
          )}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-10">
        <Routes>
          <Route path="/" element={<Private><ChallengesPage /></Private>} />
          <Route path="/scoreboard" element={<ScoreboardPage />} />
          <Route path="/team" element={<Private><TeamPage /></Private>} />
          <Route path="/admin" element={<Private><AdminPage /></Private>} />
          <Route path="*" element={<p>404: this path leads nowhere.</p>} />
        </Routes>
      </main>
    </>
  );
}
