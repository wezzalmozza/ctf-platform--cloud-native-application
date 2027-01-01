import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, fetchMyTeam, type Team } from "../api";
import { keycloak } from "../auth";
import { ErrorText, Glitch, Loading, PageTitle } from "../components/ui";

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
      className="card animate-rise"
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
      <button className="btn" disabled={mutation.isPending}>{button}</button>
      <ErrorText>{mutation.error?.message}</ErrorText>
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
    <div className="card animate-rise">
      <p>
        Invite code: <code className="select-all text-neon">{team.invite_code}</code>
      </p>
      <p className="mt-1 mb-5 text-sm text-muted">
        Share it only with your teammates. It changes when someone leaves.
      </p>
      <ul className="space-y-2">
        {team.members.map((member) => {
          const isOwner = member.user_id === team.owner_id;
          const canRemove = !isOwner && (me === team.owner_id || me === member.user_id);
          return (
            <li key={member.user_id} className="flex items-center gap-3 border-t border-line pt-2">
              <span className="text-neon">@</span>
              {member.username}
              {isOwner && <span className="text-sm text-amber">owner</span>}
              {canRemove && (
                <button
                  className="btn-ghost ml-auto"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(member.user_id)}
                >
                  {me === member.user_id ? "Leave" : "Remove"}
                </button>
              )}
            </li>
          );
        })}
      </ul>
      <ErrorText>{remove.error?.message}</ErrorText>
    </div>
  );
}

export function TeamPage() {
  const team = useQuery({ queryKey: ["team"], queryFn: fetchMyTeam });
  if (team.isPending) return <Loading />;
  if (team.error) return <p>{team.error.message}</p>;
  if (team.data)
    return (
      <>
        <PageTitle command="whoami --team">
          <Glitch>{team.data.name}</Glitch>
        </PageTitle>
        <TeamDetails team={team.data} />
      </>
    );
  return (
    <>
      <PageTitle command="./assemble-crew">
        <Glitch>Assemble your crew</Glitch>
      </PageTitle>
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
