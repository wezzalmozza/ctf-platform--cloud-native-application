import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, fetchMyTeam, type Team } from "../api";
import { keycloak } from "../auth";

interface FieldFormProps {
  label: string;
  button: string;
  maxLength: number;
  send: (value: string) => Promise<Team>;
}

function FieldForm({ label, button, maxLength, send }: FieldFormProps) {
  const [value, setValue] = useState("");
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: () => send(value),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  return (
    <form
      className="card"
      onSubmit={(event) => {
        event.preventDefault();
        mutation.mutate();
      }}
    >
      <label>
        {label}
        <input
          className="my-3"
          required
          maxLength={maxLength}
          value={value}
          onChange={(event) => setValue(event.target.value)}
        />
      </label>
      <button disabled={mutation.isPending}>{button}</button>
      {mutation.error && <p className="mt-2 text-amber-400">{mutation.error.message}</p>}
    </form>
  );
}

function TeamDetails({ team }: { team: Team }) {
  const queryClient = useQueryClient();
  const me = keycloak.subject;
  const remove = useMutation({
    mutationFn: (userId: string) => api(`/teams/me/members/${userId}`, "DELETE"),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  return (
    <div className="card">
      <p>
        Invite code: <code className="select-all text-emerald-400">{team.invite_code}</code>
      </p>
      <p className="mb-4 text-sm text-slate-400">
        Share it only with your teammates. It changes when someone leaves.
      </p>
      <ul className="space-y-2">
        {team.members.map((member) => {
          const isOwner = member.user_id === team.owner_id;
          const canRemove = !isOwner && (me === team.owner_id || me === member.user_id);
          return (
            <li key={member.user_id} className="flex items-center gap-3">
              {member.username}
              {isOwner && <span className="text-sm text-slate-400">owner</span>}
              {canRemove && (
                <button disabled={remove.isPending} onClick={() => remove.mutate(member.user_id)}>
                  {me === member.user_id ? "Leave" : "Remove"}
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {remove.error && <p className="mt-2 text-amber-400">{remove.error.message}</p>}
    </div>
  );
}

export function TeamPage() {
  const team = useQuery({ queryKey: ["team"], queryFn: fetchMyTeam });
  if (team.isPending) return <p>Loading…</p>;
  if (team.error) return <p>{team.error.message}</p>;
  if (team.data)
    return (
      <>
        <h1>{team.data.name}</h1>
        <TeamDetails team={team.data} />
      </>
    );
  return (
    <>
      <h1>Team</h1>
      <div className="grid gap-4 md:grid-cols-2">
        <FieldForm
          label="Team name"
          button="Create team"
          maxLength={40}
          send={(name) => api<Team>("/teams", "POST", { name })}
        />
        <FieldForm
          label="Invite code"
          button="Join team"
          maxLength={32}
          send={(invite_code) => api<Team>("/teams/join", "POST", { invite_code })}
        />
      </div>
    </>
  );
}
