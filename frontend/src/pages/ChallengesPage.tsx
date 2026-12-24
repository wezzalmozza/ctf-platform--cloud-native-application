import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api, type Challenge, fetchMyTeam, type Instance } from "../api";

function FlagForm({ challenge }: { challenge: Challenge }) {
  const [flag, setFlag] = useState("");
  const queryClient = useQueryClient();
  const submit = useMutation({
    mutationFn: () =>
      api<{ correct: boolean }>("/submissions", "POST", { challenge_id: challenge.id, flag }),
    onSuccess: ({ correct }) => {
      if (correct) queryClient.invalidateQueries({ queryKey: ["solved"] });
    },
  });
  return (
    <form
      className="mt-4"
      onSubmit={(event) => {
        event.preventDefault();
        submit.mutate();
      }}
    >
      <div className="flex gap-2">
        <input
          aria-label={`Flag for ${challenge.title}`}
          placeholder="CTF{...}"
          maxLength={200}
          required
          value={flag}
          onChange={(event) => setFlag(event.target.value)}
        />
        <button disabled={submit.isPending}>Submit</button>
      </div>
      <p role="status" className="mt-2 text-sm text-amber-400">
        {submit.error?.message ?? (submit.data?.correct === false && "Wrong flag.")}
      </p>
    </form>
  );
}

function InstancePanel({ challenge, instance }: { challenge: Challenge; instance?: Instance }) {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["instances"] });
  const start = useMutation({
    mutationFn: () => api("/instances", "POST", { challenge_id: challenge.id }),
    onSuccess: refresh,
  });
  const stop = useMutation({
    mutationFn: (id: string) => api(`/instances/${id}`, "DELETE"),
    onSuccess: refresh,
  });
  const error = start.error ?? stop.error;
  return (
    <div className="mt-4 text-sm">
      {instance ? (
        <div className="flex items-center gap-3">
          {instance.ready ? (
            <a
              className="text-emerald-400 underline"
              href={instance.url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open instance
            </a>
          ) : (
            <span>Starting…</span>
          )}
          <span>until {new Date(instance.expires_at * 1000).toLocaleTimeString()}</span>
          <button disabled={stop.isPending} onClick={() => stop.mutate(instance.id)}>
            Stop
          </button>
        </div>
      ) : (
        <button disabled={start.isPending} onClick={() => start.mutate()}>
          Start instance
        </button>
      )}
      {error && <p className="mt-2 text-amber-400">{error.message}</p>}
    </div>
  );
}

export function ChallengesPage() {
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

  if (challenges.isPending) return <p>Loading…</p>;
  if (challenges.error) return <p>{challenges.error.message}</p>;
  return (
    <>
      <h1>Challenges</h1>
      {team.data === null && (
        <p className="card mb-6">
          <Link className="text-emerald-400 underline" to="/team">
            Create or join a team
          </Link>{" "}
          to submit flags.
        </p>
      )}
      {challenges.data.length === 0 && <p>No challenge yet.</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {challenges.data.map((challenge) => (
          <article key={challenge.id} className="card">
            <div className="flex justify-between gap-4">
              <h2 className="font-semibold text-white">{challenge.title}</h2>
              <span className="text-emerald-400">{challenge.points} pts</span>
            </div>
            <p className="mb-3 text-sm text-slate-400">
              {challenge.category} · {challenge.difficulty}
            </p>
            <p className="whitespace-pre-line">{challenge.description}</p>
            {hasTeam && challenge.slug && instances.isSuccess && (
              <InstancePanel
                challenge={challenge}
                instance={instances.data.find((i) => i.challenge_id === challenge.id)}
              />
            )}
            {hasTeam &&
              (solved.data?.includes(challenge.id) ? (
                <p className="mt-4 text-emerald-400">✓ Solved by your team</p>
              ) : (
                <FlagForm challenge={challenge} />
              ))}
          </article>
        ))}
      </div>
    </>
  );
}
