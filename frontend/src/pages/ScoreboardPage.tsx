import { useEffect, useState } from "react";
import type { Rank } from "../api";
import { Counter, Glitch, Loading, PageTitle } from "../components/ui";

function useLiveRanking() {
  const [ranking, setRanking] = useState<Rank[]>();
  const [live, setLive] = useState(false);

  useEffect(() => {
    let socket: WebSocket;
    let retry: number;
    let stopped = false;

    const connect = () => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${window.location.host}/api/ws/scoreboard`);
      socket.onopen = () => setLive(true);
      socket.onmessage = (event) => setRanking(JSON.parse(event.data));
      socket.onclose = () => {
        if (stopped) return;
        setLive(false);
        retry = window.setTimeout(connect, 3_000);
      };
    };
    connect();
    return () => {
      stopped = true;
      window.clearTimeout(retry);
      socket.close();
    };
  }, []);

  return { ranking, live };
}

const MEDALS = ["text-amber", "text-slate-300", "text-orange-400"];

export function ScoreboardPage() {
  const { ranking, live } = useLiveRanking();
  const best = ranking?.[0]?.points || 1;
  return (
    <>
      <PageTitle command="tail -f scoreboard.log">
        <Glitch>Scoreboard</Glitch>
      </PageTitle>
      <p
        role="status"
        className={`mb-6 flex items-center gap-3 text-sm ${live ? "text-neon" : "text-amber"}`}
      >
        <span className="animate-pulse-dot h-2 w-2 rounded-full bg-current" />
        {live ? "live" : "connecting…"}
      </p>
      {!ranking && live && <Loading />}
      {ranking?.length === 0 && <p className="text-muted">No team has scored yet. Be the first!</p>}
      <ol className="space-y-3">
        {ranking?.map((row, index) => (
          <li
            key={row.team_id}
            className="card animate-rise flex items-center gap-5 py-4!"
            style={{ animationDelay: `${Math.min(index, 12) * 60}ms` }}
          >
            <span
              className={`w-10 font-display text-xl font-bold ${MEDALS[row.rank - 1] ?? "text-muted"}`}
            >
              {row.rank}
            </span>
            <div className="min-w-0 flex-1">
              <p className="mb-2 truncate font-semibold text-white">{row.team}</p>
              <div className="h-1.5 rounded-full bg-line">
                <div className="bar" style={{ width: `${(row.points / best) * 100}%` }} />
              </div>
            </div>
            <span className="font-display text-lg font-bold text-neon tabular-nums">
              <Counter value={row.points} />
            </span>
          </li>
        ))}
      </ol>
    </>
  );
}
