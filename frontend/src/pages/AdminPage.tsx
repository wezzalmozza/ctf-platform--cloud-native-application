import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { api, type Challenge } from "../api";
import { CATEGORIES, categoryOf, DIFFICULTIES } from "../categories";
import { ErrorText, Glitch, PageTitle } from "../components/ui";

export function AdminPage() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["challenges"] });
  const challenges = useQuery({
    queryKey: ["challenges"],
    queryFn: () => api<Challenge[]>("/challenges"),
  });
  const create = useMutation({
    mutationFn: (body: object) => api<Challenge>("/challenges", "POST", body),
    onSuccess: refresh,
  });
  const hide = useMutation({
    mutationFn: (id: number) => api(`/challenges/${id}`, "PATCH", { active: false }),
    onSuccess: refresh,
  });

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    create.mutate(
      { ...fields, points: Number(fields.points), slug: fields.slug || null },
      { onSuccess: () => form.reset() },
    );
  };

  const error = challenges.error ?? hide.error;
  return (
    <>
      <PageTitle command="sudo ./manage">
        <Glitch>Control room</Glitch>
      </PageTitle>
      <form className="card animate-rise mb-8 grid gap-3 md:grid-cols-2" onSubmit={onSubmit}>
        <label>
          Title
          <input name="title" required maxLength={100} />
        </label>
        <label>
          Image name (empty if there is no instance)
          <input name="slug" maxLength={50} pattern="[a-z0-9]+(-[a-z0-9]+)*" />
        </label>
        <label>
          Category
          <select name="category">
            {Object.keys(CATEGORIES).map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Difficulty
          <select name="difficulty">
            {DIFFICULTIES.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label>
          Points
          <input name="points" type="number" min={1} max={1000} defaultValue={100} required />
        </label>
        <label className="md:col-span-2">
          Description
          <textarea name="description" rows={4} required maxLength={5000} />
        </label>
        <div>
          <button className="btn" disabled={create.isPending}>Create challenge</button>
          <ErrorText>{create.error?.message}</ErrorText>
        </div>
      </form>

      <ErrorText>{error?.message}</ErrorText>
      <ul className="space-y-2">
        {challenges.data?.map((challenge) => (
          <li
            key={challenge.id}
            data-category={challenge.category}
            className="card flex items-center gap-4 py-3!"
          >
            <span className="accent w-28 text-sm">{categoryOf(challenge.category).label}</span>
            <span className="flex-1">{challenge.title}</span>
            <button
              className="btn-ghost"
              disabled={hide.isPending}
              onClick={() => hide.mutate(challenge.id)}
            >
              Hide
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}
