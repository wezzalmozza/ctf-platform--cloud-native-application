import { keycloak } from "./auth";

export interface Challenge {
  id: number;
  title: string;
  slug: string | null;
  category: string;
  difficulty: string;
  description: string;
  points: number;
}

export interface Team {
  id: number;
  name: string;
  owner_id: string;
  invite_code: string;
  members: { user_id: string; username: string }[];
}

export interface Rank {
  rank: number;
  team_id: number;
  team: string;
  points: number;
}

export interface Instance {
  id: string;
  challenge_id: number;
  url: string;
  expires_at: number;
  ready: boolean;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  // Renews the token if it expires within 30 seconds.
  await keycloak.updateToken(30).catch(() => keycloak.login());
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${keycloak.token}`,
      ...(body !== undefined && { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw new ApiError(
      response.status,
      typeof detail === "string" ? detail : `Request failed (${response.status})`,
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Turns "404: you have no team" into null instead of an error. */
export const fetchMyTeam = () =>
  api<Team>("/teams/me").catch((error) => {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  });
