# ☁️ Cloud-Native CTF Platform

A scalable, secure, and cloud-native Capture The Flag (CTF) platform built using microservices, Docker, Kubernetes, and DevSecOps practices.

## 📌 Overview

The Cloud-Native CTF Platform is a web-based cybersecurity training environment that allows users to participate in Capture The Flag competitions, solve security challenges, collaborate in teams, and compete through a real-time scoreboard.

The platform follows a microservices architecture and leverages Kubernetes to dynamically deploy isolated challenge environments. Each team can launch its own challenge instances, interact with intentionally vulnerable applications, and submit flags to earn points.

Security, scalability, isolation, and automation are fundamental principles of the project.

## 🎯 Project Objectives

- Design and implement a cloud-native microservices architecture.
- Containerize application services using Docker.
- Orchestrate services and challenge instances using Kubernetes.
- Implement secure authentication and role-based access control.
- Dynamically provision and terminate isolated challenge environments.
- Implement real-time scoring and event-driven communication.
- Automate testing, security scanning, and deployment through CI/CD.
- Monitor application performance and infrastructure health.

## 🏗️ Architecture

The platform is organized into independent microservices communicating through REST APIs and asynchronous messaging.

### Core Components

| Component | Responsibility |
|---|---|
| API Gateway | Routes incoming requests to backend services |
| Authentication Service | User authentication and authorization |
| Challenges Service | Challenge creation and management |
| Teams Service | Team creation and membership management |
| Submissions Service | Flag validation and submission tracking |
| Scoreboard Service | Real-time rankings and scoring |
| Instances Service | Dynamic Kubernetes challenge provisioning |
| Notification Service | Event and notification management |

### Infrastructure Architecture

- **Frontend:** React + TypeScript
- **Backend:** Python + FastAPI
- **Database:** PostgreSQL
- **Message Broker:** RabbitMQ
- **Cache:** Redis
- **Authentication:** Keycloak
- **Containerization:** Docker
- **Orchestration:** Kubernetes (k3s)
- **Package Management:** Helm
- **CI/CD:** GitHub Actions
- **GitOps:** Argo CD
- **Monitoring:** Prometheus + Grafana
- **Logging:** Loki

## 🚀 Main Features

### 1. User Authentication and Authorization
- Secure user authentication using Keycloak.
- JWT-based authentication.
- Role-Based Access Control (RBAC).
- Separate administrator and player permissions.

### 2. Challenge Management
- Browse available cybersecurity challenges.
- Organize challenges by category and difficulty.
- Support web exploitation, cryptography, and other security topics.
- Secure flag verification using HMAC-based mechanisms.

### 3. Team Management
- Create and manage teams.
- Invite members using invitation codes.
- Track team progress and achievements.

### 4. Dynamic Challenge Instances
- Provision isolated challenge environments on demand.
- Deploy challenge containers as Kubernetes Pods.
- Generate team-specific flags.
- Automatically terminate expired instances.
- Apply CPU and memory resource limits.

### 5. Real-Time Scoreboard
- Track team scores.
- Publish successful submissions through RabbitMQ.
- Store and update rankings using Redis.
- Deliver real-time scoreboard updates through WebSockets.

## 🔐 Security Architecture

Security is integrated throughout the platform.

| Security Mechanism | Implementation |
|---|---|
| Authentication | Keycloak + JWT |
| Authorization | Role-Based Access Control |
| Flag Protection | HMAC-SHA256 |
| Brute-force Protection | Redis-based rate limiting |
| Container Security | Non-root containers |
| Privilege Restrictions | Restricted security contexts |
| Network Isolation | Kubernetes NetworkPolicies |
| Kubernetes Permissions | Namespace-scoped RBAC |
| Resource Protection | ResourceQuota and CPU/Memory limits |
| Image Scanning | Trivy |
| Static Analysis | Semgrep |
| Secret Detection | Gitleaks |

**Important:** Challenge environments are intentionally vulnerable and must remain isolated from the platform's internal services and external networks.

## ☸️ Kubernetes Deployment

The platform uses Kubernetes to manage application services and dynamically provision challenge environments.

Key Kubernetes capabilities:

- Deployments and Services.
- Horizontal Pod Autoscaling (HPA).
- Ingress and service routing.
- ConfigMaps and Secrets.
- Readiness and liveness probes.
- NetworkPolicies.
- Namespace isolation.
- ResourceQuotas.
- Role-Based Access Control.

Helm is used to package and deploy the platform components.

## 🔄 CI/CD and GitOps

The automated delivery pipeline follows this workflow:

1. Code pushed to GitHub.
2. Automated unit and integration tests.
3. Static Application Security Testing (Semgrep).
4. Secret scanning (Gitleaks).
5. Docker image building.
6. Container vulnerability scanning (Trivy).
7. Image publishing to GitHub Container Registry.
8. Automated deployment through Argo CD.

## 📊 Monitoring and Observability

Prometheus and Grafana provide infrastructure and application monitoring.

The platform aims to monitor:

- CPU and memory consumption.
- Kubernetes Pod health.
- API response times.
- Request and error rates.
- Challenge instance availability.
- Flag submission statistics.
- Application logs through Loki.

## 📁 Project Structure

```text
ctf-platform/
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── Dockerfile
│
├── services/
│   ├── challenges/
│   ├── teams/
│   ├── submissions/
│   ├── scoreboard/
│   ├── instances/
│   └── auth/
│
├── challenges/
│   ├── web-sqli/
│   ├── web-xss/
│   ├── crypto-basic/
│   └── kit/            # 21 more: web, crypto, osint, forensics, pwn, reverse
│
├── infrastructure/
│   ├── docker/
│   ├── kubernetes/
│   └── monitoring/
│
├── deploy/
│   └── helm/
│       └── ctf-platform/
│
├── .github/
│   └── workflows/
│
├── docs/
│   ├── architecture/
│   ├── security/
│   └── deployment/
│
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## 🛠️ Development Roadmap

The project is developed incrementally to ensure that every component is tested before introducing additional infrastructure complexity.

| Phase | Description | Status |
|---|---|---|
| 1 | Backend microservices and PostgreSQL | Done |
| 2 | RabbitMQ, Redis and real-time scoreboard | Done |
| 3 | Keycloak integration and React frontend | Done |
| 4 | Kubernetes deployment with Helm | Done |
| 5 | Dynamic challenge provisioning and isolation | Done |
| 6 | CI/CD and GitOps with Argo CD | Done |
| 7 | Monitoring and observability | Done |
| 8 | Security testing and hardening | Planned |

## ⚙️ Getting Started

### Prerequisites

- Linux (Ubuntu 22.04 or 24.04 recommended).
- Docker and Docker Compose v2.
- Python 3.12.
- Node.js 20+.
- Git.

Kubernetes, kubectl, and Helm will be introduced during the deployment phase.

### Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/ctf-platform.git

cd ctf-platform
```

### Environment Configuration

Create your local environment file:

```bash
cp .env.example .env
```

Configure the required database credentials, application secrets, and service configuration.

### Start the Development Environment

Once Docker Compose configuration and application services are implemented:

```bash
docker compose up --build -d
```

Check running containers:

```bash
docker compose ps
```

View application logs:

```bash
docker compose logs -f
```

*Note: The commands above assume the corresponding services and Docker Compose configuration have been implemented.*

## 🧪 Testing

The project uses automated testing to validate application functionality and security.

- **pytest:** Backend unit and integration tests.
- **httpx:** API testing.
- **Trivy:** Container image vulnerability scanning.
- **Semgrep:** Static code analysis.
- **Gitleaks:** Secret detection.
- **Kubescape / kube-bench:** Kubernetes security assessment.

## 🔒 Security Disclaimer

This platform contains intentionally vulnerable applications designed exclusively for authorized cybersecurity training.

- Deploy challenge environments only in an isolated laboratory.
- Never expose vulnerable challenge containers directly to the public Internet.
- Restrict network communication between challenge environments and platform infrastructure.
- Never commit credentials, private keys, or sensitive configuration files.
- Apply resource limits and security policies to all challenge workloads.

Use this project only in environments you own or are explicitly authorized to test.

## 📚 Documentation

Technical documentation, architecture diagrams, deployment instructions, and security testing reports will be maintained in the `docs/` directory.

## 👩‍💻 Contributors

Developed as a cloud-native and cybersecurity engineering project.

## 📄 License

To be defined.
