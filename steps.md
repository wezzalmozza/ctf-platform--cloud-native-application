# CTF Platform: Cloud-Native Roadmap

A cloud-native Capture The Flag platform built on microservices and Kubernetes (k3s). Each challenge runs in an isolated, short-lived pod.

> **Warning:** challenges are intentionally vulnerable. Run the platform on a local network or VPN only, never on the public Internet.

## Architecture overview

```
                       [ Player / Admin ]
                          |           |
             [ Traefik Ingress ]      +--------------------+
                |            |                             |
        [ Frontend ]   [ Traefik routing ] — [ Keycloak ]  |
                             |                             |
     +------------+----------+-----------+                 |
 [ Teams ]  [ Challenges ]  [ Submissions ]  [ Instances ] |
     |            |               |               |        |
 [Postgres]   [Postgres]      [Postgres]    [ K8s API ]    |
                                  |               |        |
                            [ RabbitMQ ]          v        v
                                  |         +------------------+
                            [ Scoreboard ]  | ns: challenges   |
                              [ Redis ]     | vulnerable pods  |
                                            +------------------+
```

| Service | Role | Tech |
|---|---|---|
| Frontend | Player and admin UI | React, TypeScript, Vite |
| Keycloak | Authentication, `player` / `admin` roles | Keycloak, OIDC, JWT |
| Teams | Teams, members, invite codes | FastAPI, PostgreSQL |
| Challenges | Catalog, categories, points | FastAPI, PostgreSQL |
| Submissions | Flag verification, anti-bruteforce | FastAPI, RabbitMQ |
| Scoreboard | Real-time ranking | FastAPI, WebSocket, Redis |
| Instances | Creates and deletes challenge pods | Python, Kubernetes client |

## Main flow

1. The player logs in and picks a challenge.
2. **Instances** creates a private pod and returns its URL.
3. The player exploits the vulnerability and finds the flag.
4. **Submissions** verifies the flag and publishes `flag.solved`.
5. **Scoreboard** updates the ranking in real time.
6. The pod is deleted automatically after 30 minutes.

## Repository layout

```
ctf-platform/
├── frontend/
├── services/{teams,challenges,submissions,scoreboard,instances}/
├── challenges/{web-sqli,web-xss,crypto-basic}/
├── deploy/{helm,network-policies,rbac}/
├── docs/
├── .github/workflows/
└── docker-compose.yml
```

## Golden rule

Only move to the next phase when the previous one works end to end.

---

## Phase 0: Preparation (1-2 days)

**Machine:** Linux (Ubuntu 22.04/24.04) or a Linux VM, 4 CPU, 8 GB RAM minimum (16 GB recommended), 40 GB disk, host-only or NAT network.

**Tools:** Docker + Compose v2, Python 3.12, Node.js 20+, k3s (later), kubectl, Helm, k9s, Git, curl/Postman/Bruno, VS Code.

- [ ] Create the repository with the layout above
- [ ] Add `.gitignore`, `.env.example`, `README.md`
- [ ] Enable **Gitleaks as a pre-commit hook** from day one

## Phase 1: Core backend with Docker Compose (1-2 weeks)

**Goal:** play a minimal CTF through the API only (curl/Postman).

- [ ] **1.1 PostgreSQL:** one container, one database per service (`teams_db`, `challenges_db`, `submissions_db`), initialized via `docker-entrypoint-initdb.d/`
- [ ] **1.2 Challenges service:** FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2, pytest, httpx
  - `GET /challenges` (never expose flags), `GET /challenges/{id}`, `POST /challenges` (admin only)
  - Model: `id, title, category, description, points, difficulty, active`
- [ ] **1.3 Teams service:** `POST /teams`, `GET /teams/{id}`, `POST /teams/{id}/members`, invite codes
- [ ] **1.4 Submissions service:**
  - `POST /submissions` with `{challenge_id, flag}`
  - Constant-time comparison (`hmac.compare_digest`)
  - One solve per team per challenge
  - Rate limiting (e.g. 5 attempts/minute/team)
  - Log every attempt
  - **Per-team flags** derived with HMAC-SHA256 from `team_id` and `challenge_id`, so flags never need to be stored
- [ ] **1.5 `docker-compose.yml`:** Postgres + 3 services, with healthchecks and `depends_on: condition: service_healthy`

**Validation:** with curl, create a team, list challenges, submit a flag, and see the correct flag accepted only once.

## Phase 2: Scoreboard, Keycloak and Frontend (2 weeks)

- [ ] **2.1 Messaging:** add RabbitMQ and Redis to Compose; Submissions publishes `flag.solved` (`{team_id, challenge_id, points, timestamp}`) with aio-pika
- [ ] **2.2 Scoreboard:** RabbitMQ consumer, Redis sorted set (`ZINCRBY`), `GET /scoreboard`, WebSocket `/ws/scoreboard`, persistent copy in Postgres
- [ ] **2.3 Keycloak:** realm `ctf`, public PKCE client `ctf-frontend`, roles `player` and `admin`; every service validates the JWT (PyJWT + JWKS) and checks roles
- [ ] **2.4 Frontend:** Vite, React, TypeScript, TanStack Query, React Router, Tailwind, `keycloak-js`; pages for login, challenges, flag submission, live scoreboard, team, admin; served by Nginx (multi-stage Dockerfile)
- [ ] **2.5 Routing:** Traefik handles path-based routing (`/api/teams`, `/api/challenges`, ...) instead of a custom API gateway

**Validation:** two browsers, two teams; solving a challenge updates the ranking live.

## Phase 3: Deployment on k3s with Helm (1-2 weeks)

- [ ] **3.1 Install k3s** (Traefik and metrics-server included)
- [ ] **3.2 Image registry:** GitHub Container Registry (ghcr.io) or an in-cluster registry
- [ ] **3.3 Helm chart** in `deploy/helm/ctf-platform/`: Deployment, Service, ConfigMap/Secret, IngressRoute, TLS (self-signed or cert-manager), resource requests/limits, readiness and liveness probes; Bitnami charts for Postgres, RabbitMQ, Redis, Keycloak
- [ ] **3.4 Autoscaling:** HorizontalPodAutoscaler on Submissions and Scoreboard (2 to 6 replicas, 70% CPU)

**Validation:** `helm install` from scratch works; killing a pod brings it back automatically.

## Phase 4: Instances service and isolation (2-3 weeks)

- [ ] **4.1 Namespace `challenges`** with Pod Security `restricted` enforced
- [ ] **4.2 Three challenges**, each non-root with a read-only filesystem and the flag read from the `FLAG` env var:
  - `web-sqli`: Flask + SQLite, SQL injection login
  - `web-xss`: reflected XSS, flag in a cookie or simulated admin page
  - `crypto-basic`: XOR or Caesar ciphertext to break
- [ ] **4.3 NetworkPolicy:** `default-deny-all` (ingress and egress), then allow ingress only from Traefik on the challenge port; no egress. Test it for real.
- [ ] **4.4 RBAC:** a namespaced `Role` (pods, services: create/get/list/delete) bound to the Instances ServiceAccount. Never a `ClusterRole`.
- [ ] **4.5 Instances service:**
  - `POST /instances` and `DELETE /instances/{id}`
  - Limit to 1-2 instances per team
  - Inject the HMAC team flag
  - Hardened `securityContext`: non-root, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, drop all capabilities, `automountServiceAccountToken: false`, CPU/RAM limits
  - Label pods with `team`, `challenge`, `expires-at`
  - Background cleanup deletes pods after 30 minutes
- [ ] **4.6 ResourceQuota** on the `challenges` namespace
- [ ] **4.7 gVisor** (optional, last): `RuntimeClass` + containerd configuration

**Validation:** launch an instance from the UI, exploit it, submit the flag, and watch the pod disappear after 30 minutes.

## Phase 5: CI/CD, monitoring and attack tests (2 weeks)

- [ ] **5.1 GitHub Actions:** `push → pytest → Semgrep → Gitleaks → docker build → Trivy → registry`; fail on critical vulnerabilities (informational only for the intentionally vulnerable challenge images)
- [ ] **5.2 Argo CD (GitOps):** `Application` pointing at `deploy/helm/`, automated sync with `selfHeal`; CI updates the image tag
- [ ] **5.3 Observability:** kube-prometheus-stack (Prometheus, Grafana, Alertmanager), Loki + Promtail/Alloy, `/metrics` via `prometheus-fastapi-instrumentator`; Tempo optional
- [ ] **5.4 Attack tests** from a compromised challenge pod, all of which must fail:
  - reaching Postgres, RabbitMQ or other services (NetworkPolicy)
  - calling the Kubernetes API (no token)
  - writing to disk (read-only filesystem)
  - running as root or privileged (Pod Security)
  - scanning the internal network
- [ ] **5.5 Platform tests:** flag bruteforce is rate limited, admin routes return 403 for `player` tokens, another team's flag is rejected
- [ ] **5.6 Audit and document:** `nmap`, `kube-bench`, `kubescape`, `kube-hunter`; record results and screenshots in `docs/`

## Security summary

| Risk | Protection |
|---|---|
| A challenge pod attacks the platform | Dedicated namespace, default-deny NetworkPolicy, minimal openings |
| Container escape | Non-root, no privileged, Pod Security Standards, gVisor (optional) |
| Stolen Kubernetes API access | `automountServiceAccountToken: false` |
| Over-privileged Instances service | Namespaced RBAC `Role` only |
| Cluster exhaustion | ResourceQuota, CPU/RAM limits, 30-minute TTL |
| Flag sharing and bruteforce | Per-team HMAC flags, rate limiting |

## Priority order

1. Repository and tools
2. Challenges, Teams, Submissions (Compose)
3. RabbitMQ and Scoreboard (Redis, WebSocket)
4. Keycloak and Frontend
5. k3s, Helm, HPA
6. Vulnerable challenges, NetworkPolicy, RBAC
7. Instances service
8. CI/CD and Argo CD
9. Prometheus, Grafana, Loki
10. Attack tests and documentation
11. Bonus: Tempo, gVisor, more challenges

## Common pitfalls

- Writing Kubernetes YAML before the app works in Docker Compose
- Storing flags in plaintext in the database or in Git
- Giving the Instances service a `ClusterRole`
- Forgetting `resources.limits` on challenge pods
- Exposing the platform to the Internet
- Skipping documentation
