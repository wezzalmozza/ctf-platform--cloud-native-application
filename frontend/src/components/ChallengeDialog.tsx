import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type Challenge, type Instance } from "../api";
import { categoryOf } from "../categories";
import { ErrorText } from "./ui";

/** Sparks around the "solved" message. */
function Burst() {
  return (
    <span aria-hidden className="pointer-events-none absolute top-1/2 left-1/2">
      {Array.from({ length: 20 }, (_, i) => (
        <span
          key={i}
          className="animate-burst absolute h-1 w-5 rounded-full bg-(--accent)"
          style={{ "--angle": `${i * 18}deg` } as CSSProperties}
        />
      ))}
    </span>
  );
}

function FlagForm({ challenge, onSolved }: { challenge: Challenge; onSolved: () => void }) {
  const [flag, setFlag] = useState("");
  const queryClient = useQueryClient();
  const submit = useMutation({
    mutationFn: () =>
      api<{ correct: boolean }>("/submissions", "POST", {
        challenge_id: challenge.id,
        flag: flag.trim(),
      }),
    onSuccess: ({ correct }) => {
      if (!correct) return;
      onSolved();
      queryClient.invalidateQueries({ queryKey: ["solved"] });
    },
  });
  return (
    <form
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
          autoComplete="off"
          spellCheck={false}
          value={flag}
          onChange={(event) => setFlag(event.target.value)}
        />
        <button className="btn" disabled={submit.isPending}>
          {submit.isPending ? "Checking…" : "Submit"}
        </button>
      </div>
      <ErrorText key={submit.submittedAt}>
        {submit.error?.message ?? (submit.data?.correct === false && "Access denied: wrong flag.")}
      </ErrorText>
    </form>
  );
}

function TimeLeft({ until }: { until: number }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor(until - now / 1000));
  return (
    <span className="tabular-nums text-muted">
      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")} left
    </span>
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
  return (
    <section className="rounded-lg border border-line bg-void/60 p-4">
      {instance ? (
        <div className="flex flex-wrap items-center gap-3">
          {instance.ready ? (
            <a className="btn" href={instance.url} target="_blank" rel="noopener noreferrer">
              Open target ↗
            </a>
          ) : (
            <span role="status" className="accent">
              Booting target<span className="animate-blink">▊</span>
            </span>
          )}
          <TimeLeft until={instance.expires_at} />
          <button
            className="btn-ghost ml-auto"
            disabled={stop.isPending}
            onClick={() => stop.mutate(instance.id)}
          >
            Stop
          </button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm text-muted">Your team gets its own private target.</span>
          <button className="btn" disabled={start.isPending} onClick={() => start.mutate()}>
            {start.isPending ? "Launching…" : "▶ Start instance"}
          </button>
        </div>
      )}
      <ErrorText>{(start.error ?? stop.error)?.message}</ErrorText>
    </section>
  );
}

interface Props {
  challenge: Challenge;
  instance?: Instance;
  canLaunch: boolean;
  hasTeam: boolean;
  solved: boolean;
  onClose: () => void;
}

export function ChallengeDialog({ challenge, instance, canLaunch, hasTeam, solved, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [justSolved, setJustSolved] = useState(false);
  const category = categoryOf(challenge.category);

  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog
      ref={ref}
      data-category={challenge.category}
      aria-labelledby="challenge-title"
      className="m-auto w-[min(40rem,calc(100vw-2rem))] bg-transparent p-0 text-slate-200"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => event.target === event.currentTarget && onClose()}
    >
      <div className="animate-rise space-y-5 rounded-xl border border-(--accent)/50 bg-panel p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="accent mb-1 text-sm">
              {category.icon} {category.label} · {challenge.difficulty} · {challenge.points} pts
            </p>
            <h2 id="challenge-title" className="font-display text-xl font-bold text-white">
              {challenge.title}
            </h2>
          </div>
          <button className="btn-ghost" aria-label="Close" onClick={onClose}>
            ✕
          </button>
        </div>
        <p className="leading-relaxed whitespace-pre-line text-slate-300">{challenge.description}</p>
        {canLaunch && challenge.slug && <InstancePanel challenge={challenge} instance={instance} />}
        {!hasTeam ? (
          <p>
            <Link className="accent underline" to="/team">
              Create or join a team
            </Link>{" "}
            to start the target and submit flags.
          </p>
        ) : solved || justSolved ? (
          <p
            role="status"
            className="accent relative rounded-lg border border-current p-4 text-center font-display font-bold"
          >
            {justSolved && <Burst />}✓ Solved by your team
          </p>
        ) : (
          <FlagForm challenge={challenge} onSolved={() => setJustSolved(true)} />
        )}
      </div>
    </dialog>
  );
}
