# ctf-platform--cloud-native-application
Guide complet : plateforme CTF cloud native

Voici toutes les étapes, dans l'ordre, avec les outils et les pièges à éviter. Une règle domine tout : ne passe à la phase suivante que quand la précédente marche de bout en bout. Le plus gros risque est de vouloir tout faire d'un coup (Kubernetes + Keycloak + CI/CD), de se perdre et d'abandonner.

Phase 0 : Préparation (1 à 2 jours)

Machine

Linux (Ubuntu 22.04/24.04) ou une VM Linux : 4 CPU, 8 Go de RAM, 40 Go de disque minimum. 16 Go de RAM sont plus confortables pour k3s, Keycloak et Prometheus ensemble.
Réseau local uniquement (VM en réseau host-only/NAT), car les challenges sont vulnérables.

Outils à installer

Besoin	Outil
Conteneurs	Docker + Docker Compose v2
Langage backend	Python 3.12
Frontend	Node.js 20+
Kubernetes	k3s (plus tard)
CLI K8s	kubectl, Helm, k9s (très pratique)
Versioning	Git + dépôt GitHub
API/test	curl, Postman ou Bruno
Éditeur	VS Code

Actions

Crée le dépôt ctf-platform/ avec l'arborescence de tes notes.
Ajoute tout de suite un .gitignore, un .env.example et un README.md.
Active Gitleaks en pre-commit dès le début : un secret commité est impossible à retirer proprement.
Phase 1 : Backend de base avec Docker Compose (1 à 2 semaines)

Objectif : jouer un CTF minimal via l'API (curl/Postman), sans interface.

Étape 1.1 : PostgreSQL
Un seul conteneur Postgres au départ, avec une base par service (teams_db, challenges_db, submissions_db). Ça respecte l'idée microservices sans multiplier les conteneurs.
Script d'init dans docker-entrypoint-initdb.d/.
Étape 1.2 : Premier service, Challenges

Commence par le plus simple. Stack recommandée :

FastAPI + Uvicorn
SQLAlchemy 2.0 + Alembic (migrations)
Pydantic v2 (validation)
pytest + httpx (tests)

Fonctionnalités :

GET /challenges : liste (sans les flags !)
GET /challenges/{id}
POST /challenges : admin seulement
Modèle : id, titre, catégorie, description, points, difficulté, flag_hash, actif

⚠️ Ne stocke jamais le flag en clair : hash (SHA-256 avec sel) ou HMAC.

Structure type d'un service :

services/challenges/
├── app/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── routes.py
│   └── db.py
├── alembic/
├── tests/
├── Dockerfile
└── requirements.txt

Dockerfile (déjà sécurisé, utile pour la suite) :

dockerfile
FROM python:3.12-slim
RUN useradd -u 10001 -m app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
Étape 1.3 : Service Teams
POST /teams, GET /teams/{id}, POST /teams/{id}/members
Un code d'invitation pour rejoindre une équipe.
Étape 1.4 : Service Submissions

Le cœur logique du CTF :

POST /submissions avec {challenge_id, flag}
Compare le hash au flag attendu (comparaison à temps constant : hmac.compare_digest)
Empêche de résoudre deux fois le même challenge pour la même équipe
Anti-bruteforce : rate limiting (ex. 5 essais/minute/équipe), avec slowapi ou un compteur Redis
Enregistre chaque tentative (équipe, challenge, date, succès/échec)

Flags uniques par équipe (bonne idée de tes notes) :

python
import hmac, hashlib
def team_flag(secret: bytes, team_id: int, chall_id: int) -> str:
    h = hmac.new(secret, f"{team_id}:{chall_id}".encode(), hashlib.sha256)
    return "CTF{" + h.hexdigest()[:32] + "}"

Le service Instances injectera ce flag dans le pod, et Submissions le recalculera pour vérifier. Plus besoin de stocker les flags.

Étape 1.5 : docker-compose.yml

Postgres + 3 services. Utilise des healthchecks et depends_on: condition: service_healthy.

✅ Critère de validation phase 1 : avec curl, tu crées une équipe, tu listes les challenges, tu soumets un flag, et le bon flag est accepté une seule fois.

Phase 2 : Scoreboard, Keycloak et Frontend (2 semaines)
Étape 2.1 : RabbitMQ + Redis
Ajoute rabbitmq:3-management et redis:7 dans Docker Compose.
Submissions publie l'événement flag.solved ({team_id, challenge_id, points, timestamp}) via la librairie aio-pika (ou pika).
Étape 2.2 : Service Scoreboard
Un consumer RabbitMQ écoute flag.solved.
Il met à jour un Sorted Set Redis (ZINCRBY scoreboard points team_id).
GET /scoreboard lit le classement depuis Redis.
WebSocket /ws/scoreboard pousse les changements en temps réel (FastAPI le gère nativement).
Garde aussi une copie persistante (Postgres) pour reconstruire Redis si besoin.
Étape 2.3 : Keycloak
Image quay.io/keycloak/keycloak (mode dev d'abord, avec sa base Postgres).
Crée un realm ctf, un client ctf-frontend (public, PKCE) et deux rôles : player et admin.
Dans chaque service FastAPI, ajoute une dépendance qui valide le JWT (librairie python-jose ou PyJWT, avec les clés JWKS de Keycloak) et vérifie le rôle.
Routes admin (création de challenge) → rôle admin.

💡 Si Keycloak te bloque, commence avec un login JWT maison très simple, puis migre. Mais garde Keycloak comme objectif, il fait partie de la valeur du projet.

Étape 2.4 : Frontend React
Vite + React + TypeScript, TanStack Query pour les appels API, React Router, Tailwind pour le style, keycloak-js pour l'auth.
Pages : login, liste des challenges, détail + soumission de flag, scoreboard live, page équipe, panneau admin.
Sers-le avec Nginx dans un Dockerfile multi-stage.
Étape 2.5 : Routage

Pour l'API Gateway du schéma, ne code rien de plus : Traefik fait ce travail (routage par chemin /api/teams, /api/challenges…). Chaque service valide lui-même le JWT. Tu évites un composant en plus.

✅ Critère de validation phase 2 : deux navigateurs, deux équipes, tu résous un challenge et le classement bouge en direct.

Phase 3 : Déploiement sur k3s avec Helm (1 à 2 semaines)
Étape 3.1 : Installer k3s
bash
curl -sfL https://get.k3s.io | sh -
sudo kubectl get nodes
mkdir -p ~/.kube && sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config
sudo chown $USER ~/.kube/config

Traefik est déjà inclus.

Étape 3.2 : Registry d'images
Simple : GitHub Container Registry (ghcr.io).
Local : un registry Docker dans le cluster (à configurer dans /etc/rancher/k3s/registries.yaml).
Étape 3.3 : Chart Helm

Crée un chart dans deploy/helm/ctf-platform/ avec, pour chaque service :

Deployment (replicas, resources.requests/limits, readinessProbe, livenessProbe)
Service
ConfigMap / Secret
Ingress (ou IngressRoute Traefik) + TLS (certificat auto-signé ou cert-manager)
values.yaml pour tout paramétrer

Pour Postgres, RabbitMQ, Redis et Keycloak, utilise les charts Bitnami comme dépendances Helm (inutile de les écrire toi-même). Pour le stockage, k3s fournit local-path.

Ajoute les probes partout : elles servent à l'auto-guérison et à la résilience de ton schéma.

Étape 3.4 : HPA
yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: submissions}
  minReplicas: 2
  maxReplicas: 6
  metrics:
  - type: Resource
    resource: {name: cpu, target: {type: Utilization, averageUtilization: 70}}

Il nécessite des resources.requests définies, et metrics-server (inclus dans k3s).

✅ Critère de validation phase 3 : helm install depuis zéro et la plateforme marche. Tu tues un pod et il revient tout seul.

Phase 4 : Service Instances et isolation (2 à 3 semaines)

C'est la partie la plus intéressante et la plus risquée du projet.

Étape 4.1 : Le namespace challenges
bash
kubectl create namespace challenges
kubectl label ns challenges pod-security.kubernetes.io/enforce=restricted
Étape 4.2 : Les 3 challenges

Une image Docker par challenge, volontairement vulnérable, dans challenges/ :

web-sqli : petite app Flask avec SQLite, login vulnérable à l'injection SQL. Le flag est dans une table.
web-xss : app avec un champ réfléchi, et le flag est dans un cookie ou une page admin simulée.
crypto-basic : un script ou une page qui donne un texte chiffré en XOR ou César, à casser.

Chaque image : non-root, système de fichiers en lecture seule si possible, flag lu depuis la variable d'environnement FLAG.

Étape 4.3 : NetworkPolicy « deny all »
yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: default-deny-all, namespace: challenges}
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]

Puis ouvre le strict minimum :

Ingress : seulement depuis Traefik (namespace kube-system), sur le port du challenge.
Egress : rien (ou seulement le DNS si nécessaire). Un pod vulnérable ne doit pas pouvoir joindre Postgres, l'API K8s ni Internet.

⚠️ k3s inclut un contrôleur de NetworkPolicy (kube-router), donc elles sont appliquées. Vérifie quand même avec un test réel.

Étape 4.4 : RBAC pour le service Instances
yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: {name: instances-manager, namespace: challenges}
rules:
- apiGroups: [""]
  resources: ["pods", "services"]
  verbs: ["create", "get", "list", "delete"]

Plus un RoleBinding vers le ServiceAccount du service Instances. Un Role (pas un ClusterRole) limite les droits au namespace challenges.

Étape 4.5 : Le service Instances
Librairie kubernetes (client Python officiel), avec config.load_incluster_config().
POST /instances {challenge_id} :
Vérifie que l'équipe n'a pas déjà une instance (limite : 1 à 2 par équipe).
Calcule le flag d'équipe (HMAC).
Crée un Pod avec le securityContext durci et un Service.
Étiquette avec team, challenge, expires-at.
Renvoie l'URL.
DELETE /instances/{id}
Nettoyage : une tâche de fond (ou un CronJob) supprime les pods dont expires-at est dépassé (30 min).

Securitycontext du pod de challenge :

yaml
automountServiceAccountToken: false
securityContext: {runAsNonRoot: true, seccompProfile: {type: RuntimeDefault}}
containers:
- securityContext:
    allowPrivilegeEscalation: false
    readOnlyRootFilesystem: true
    capabilities: {drop: ["ALL"]}
  resources:
    limits: {cpu: "250m", memory: "128Mi"}
Étape 4.6 : ResourceQuota
yaml
apiVersion: v1
kind: ResourceQuota
metadata: {name: challenges-quota, namespace: challenges}
spec:
  hard: {pods: "40", requests.cpu: "4", requests.memory: 4Gi}
Étape 4.7 : gVisor (optionnel)

À faire seulement à la fin, car il demande une configuration de containerd et une RuntimeClass.

✅ Critère de validation phase 4 : tu lances une instance depuis le frontend, tu exploites la faille, tu trouves le flag, il est accepté, et le pod disparaît après 30 min.

Phase 5 : CI/CD, monitoring et tests d'attaque (2 semaines)
Étape 5.1 : GitHub Actions

Un workflow par service (ou une matrice) :

push → tests (pytest) → Semgrep (SAST) → Gitleaks → docker build → Trivy (scan image) → push registry
Fais échouer le pipeline sur les vulnérabilités critiques.
Pour les images des challenges vulnérables, mets Trivy en mode « informatif » (elles sont vulnérables exprès).
Étape 5.2 : Argo CD (GitOps)
Installe Argo CD dans le namespace argocd.
Crée une Application qui pointe vers deploy/helm/ dans ton dépôt.
Le CI met à jour le tag d'image dans values.yaml, et Argo CD déploie automatiquement (automated sync + selfHeal).
Il est recommandé d'avoir un second dépôt (ou dossier) de configuration pour séparer code et déploiement, mais un seul dépôt suffit pour commencer.
Étape 5.3 : Observabilité
kube-prometheus-stack (Helm) : Prometheus + Grafana + Alertmanager en une installation.
Loki + Promtail (ou Grafana Alloy) pour les logs.
Tempo : à garder pour la fin ; c'est optionnel et demande d'instrumenter le code avec OpenTelemetry.
Dans FastAPI, expose /metrics avec prometheus-fastapi-instrumentator.
Dashboards utiles : requêtes par service, erreurs, soumissions de flags, nombre de pods de challenge, usage CPU/RAM.
Étape 5.4 : Tests d'attaque (le but sécurité du projet)

Depuis un pod de challenge compromis, vérifie que tout échoue :

Joindre Postgres, RabbitMQ ou le service Teams : bloqué par NetworkPolicy.
Appeler l'API Kubernetes (curl https://kubernetes.default.svc) : pas de token, donc refusé.
Écrire sur le disque : read-only.
Passer root ou utiliser privileged : refusé par Pod Security.
Scanner le réseau interne : rien d'accessible.

Côté plateforme :

Bruteforce de flags : le rate limiting bloque.
Accès à une route admin avec un token player : 403.
Tester un flag d'une autre équipe : refusé.

Outils : nmap, curl, kube-bench, kubescape ou kube-hunter pour auditer le cluster. Documente les résultats avec des captures (excellent pour un rapport ou un portfolio).

Ordre de priorité, en résumé
Dépôt + outils
Challenges → Teams → Submissions (Compose)
RabbitMQ → Scoreboard (Redis, WebSocket)
Keycloak → Frontend
k3s + Helm + HPA
Challenges vulnérables + NetworkPolicy + RBAC
Service Instances
CI/CD + Argo CD
Prometheus/Grafana/Loki
Tests d'attaque + documentation
Bonus : Tempo, gVisor, plus de challenges
Pièges fréquents
Écrire du YAML Kubernetes avant que Docker Compose marche : fais d'abord marcher l'application.
Flags en clair dans la base ou dans Git : à proscrire.
Donner un ClusterRole à Instances : toujours un Role limité.
Oublier les resources.limits : un pod de challenge peut faire tomber le nœud.
Exposer la plateforme sur Internet : garde-la en LAN/VPN.
Ne pas documenter : tiens un docs/ avec schémas, décisions et résultats de tests.
