import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api, type Challenge, fetchMyTeam, type Instance } from "../api";
import { CATEGORIES, categoryOf, DIFFICULTIES } from "../categories";
import { ChallengeDialog } from "../components/ChallengeDialog";
import { Counter, Glitch, Loading, PageTitle } from "../components/ui";

function Difficulty({ value }: { value: string }) {
  const level = DIFFICULTIES.indexOf(value) + 1;
  return (
    <span className="flex items-center gap-2 text-xs text-muted">
      <span aria-hidden className="flex gap-1">
        {DIFFICULTIES.map((name, i) => (
          <span
            key={name}
            className={`h-3 w-1.5 rounded-sm ${i < level ? "bg-(--accent)" : "bg-line"}`}
          />
        ))}
      </span>
      {value}
    </span>
  );
}

interface CardProps {
  challenge: Challenge;
  index: number;
  solved: boolean;
  running: boolean;
  onOpen: () => void;
}

function ChallengeCard({ challenge, index, solved, running, onOpen }: CardProps) {
  return (
    <li className="animate-rise flex" style={{ animationDelay: `${index * 60}ms` }}>
      <button className="card challenge" onClick={onOpen}>
        <span className="flex w-full items-start justify-between gap-3">
          <span className="font-semibold text-white">{challenge.title}</span>
          <span className="accent font-display font-bold">{challenge.points}</span>
        </span>
        <span className="mt-2 mb-5 line-clamp-3 text-sm text-muted">{challenge.description}</span>
        <span className="mt-auto flex w-full items-center justify-between">
          <Difficulty value={challenge.difficulty} />
          {solved ? (
            <span className="accent text-xs font-semibold">✓ solved</span>
          ) : (
            running && (
              <span className="accent flex items-center gap-2 text-xs">
                <span className="animate-pulse-dot h-2 w-2 rounded-full bg-current" />
                running
              </span>
            )
          )}
        </span>
      </button>
    </li>
  );
}

function Stat({ label, value, total }: { label: string; value: number; total: number }) {
  return (
    <div className="card animate-rise">
      <p className="text-sm text-muted">{label}</p>
      <p className="my-2 font-display text-2xl font-bold text-white">
        <Counter value={value} />
        <span className="text-base text-muted"> / {total}</span>
      </p>
      <div className="h-1.5 rounded-full bg-line">
        <div className="bar" style={{ width: `${total ? (value / total) * 100 : 0}%` }} />
      </div>
    </div>
  );
}

const points = (challenges: Challenge[]) => challenges.reduce((sum, c) => sum + c.points, 0);

export function ChallengesPage() {
  const [category, setCategory] = useState<string>();
  const [difficulty, setDifficulty] = useState("");
  const [search, setSearch] = useState("");
  const [openId, setOpenId] = useState<number>();

  const challenges = useQuery({
    queryKey: ["challenges"],
    queryFn: () => api<Challenge[]>("/challenges"),
  });
  const team = useQuery({ queryKey: ["team"], queryFn: fetchMyTeam });
  const hasTeam = Boolean(team.data);
  const solved = useQuery({
    queryKey: ["solved"],
    queryFn: () => api<number[]>("/submissions/solved"),
    enabled: hasTeam,
  });
  const instances = useQuery({
    queryKey: ["instances"],
    queryFn: () => api<Instance[]>("/instances"),
    enabled: hasTeam,
    refetchInterval: (query) => (query.state.status === "error" ? false : 5_000),
  });

  if (challenges.isPending) return <Loading />;
  if (challenges.error) return <p role="alert">{challenges.error.message}</p>;

  const all = challenges.data;
  const isSolved = (challenge: Challenge) => solved.data?.includes(challenge.id) ?? false;
  const instanceOf = (challenge: Challenge) =>
    instances.data?.find((instance) => instance.challenge_id === challenge.id);
  const done = all.filter(isSolved);
  // Known categories in display order, then any other.
  const names = [...new Set([...Object.keys(CATEGORIES), ...all.map((c) => c.category)])].filter(
    (name) => all.some((c) => c.category === name),
  );
  const visible = all.filter(
    (c) =>
      (!category || c.category === category) &&
      (!difficulty || c.difficulty === difficulty) &&
      c.title.toLowerCase().includes(search.trim().toLowerCase()),
  );
  const open = all.find((c) => c.id === openId);

  return (
    <>
      <PageTitle command="ls ./challenges">
        <Glitch>Choose your target</Glitch>
      </PageTitle>

      {team.data === null && (
        <p className="card animate-rise mb-6">
          <Link className="text-neon underline" to="/team">
            Create or join a team
          </Link>{" "}
          to start targets and submit flags.
        </p>
      )}
      {hasTeam && (
        <div className="mb-8 grid gap-4 sm:grid-cols-2">
          <Stat label="Challenges solved" value={done.length} total={all.length} />
          <Stat label="Points captured" value={points(done)} total={points(all)} />
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        <button
          className="btn-ghost"
          aria-pressed={!category}
          onClick={() => setCategory(undefined)}
        >
          All <span className="text-xs text-muted">{all.length}</span>
        </button>
        {names.map((name) => {
          const inside = all.filter((c) => c.category === name);
          return (
            <button
              key={name}
              data-category={name}
              className="btn-ghost"
              aria-pressed={category === name}
              onClick={() => setCategory(name)}
            >
              <span aria-hidden className="accent">
                {categoryOf(name).icon}
              </span>
              {categoryOf(name).label}
              <span className="text-xs text-muted">
                {inside.filter(isSolved).length}/{inside.length}
              </span>
            </button>
          );
        })}
      </div>
      <div className="mb-10 flex flex-wrap gap-2">
        <input
          className="min-w-40 flex-1"
          type="search"
          aria-label="Search a challenge"
          placeholder="grep -i …"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <select
          className="w-auto!"
          aria-label="Difficulty"
          value={difficulty}
          onChange={(event) => setDifficulty(event.target.value)}
        >
          <option value="">Any difficulty</option>
          {DIFFICULTIES.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </div>

      {visible.length === 0 && (
        <p className="text-muted">{all.length ? "No match found." : "No challenge yet."}</p>
      )}
      {names.map((name) => {
        const inside = visible.filter((c) => c.category === name);
        if (inside.length === 0) return null;
        return (
          <section key={name} data-category={name} className="mb-12">
            <div className="mb-4 flex flex-wrap items-baseline gap-x-3">
              <h2 className="font-display text-xl font-bold text-white">
                <span aria-hidden className="accent mr-3">
                  {categoryOf(name).icon}
                </span>
                {categoryOf(name).label}
              </h2>
              <p className="text-sm text-muted">{categoryOf(name).tagline}</p>
            </div>
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {inside.map((challenge, index) => (
                <ChallengeCard
                  key={challenge.id}
                  challenge={challenge}
                  index={index}
                  solved={isSolved(challenge)}
                  running={Boolean(instanceOf(challenge))}
                  onOpen={() => setOpenId(challenge.id)}
                />
              ))}
            </ul>
          </section>
        );
      })}

      {open && (
        <ChallengeDialog
          key={open.id}
          challenge={open}
          instance={instanceOf(open)}
          canLaunch={hasTeam && instances.isSuccess}
          hasTeam={hasTeam}
          solved={isSolved(open)}
          onClose={() => setOpenId(undefined)}
        />
      )}
    </>
  );
}
