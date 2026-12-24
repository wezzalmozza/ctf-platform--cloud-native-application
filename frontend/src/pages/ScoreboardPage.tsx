import { useEffect, useState } from "react";
import type { Rank } from "../api";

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

export function ScoreboardPage() {
  const { ranking, live } = useLiveRanking();
  return (
    <>
      <h1>
        Scoreboard{" "}
        <span className={`text-sm ${live ? "text-emerald-400" : "text-amber-400"}`}>
          {live ? "● live" : "○ connecting…"}
        </span>
      </h1>
      {ranking?.length === 0 && <p>No team has scored yet.</p>}
      {ranking && ranking.length > 0 && (
        <table className="card w-full text-left">
          <thead className="text-slate-400">
            <tr>
              <th className="p-3">#</th>
              <th className="p-3">Team</th>
              <th className="p-3 text-right">Points</th>
            </tr>
          </thead>
          <tbody>
            {ranking.map((row) => (
              <tr key={row.team_id} className="border-t border-slate-800">
                <td className="p-3">{row.rank}</td>
                <td className="p-3">{row.team}</td>
                <td className="p-3 text-right">{row.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
