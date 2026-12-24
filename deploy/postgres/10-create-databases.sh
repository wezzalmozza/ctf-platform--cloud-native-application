#!/bin/sh
# Run once by the postgres image, when the data volume is empty.
# Creates one database per service, reachable only by that service's user.
set -eu

for service in teams challenges submissions keycloak; do
  export DB_NAME="${service}_db" DB_USER="${service}_user"
  case $service in
    teams)       export DB_PASS="$TEAMS_DB_PASSWORD" ;;
    challenges)  export DB_PASS="$CHALLENGES_DB_PASSWORD" ;;
    submissions) export DB_PASS="$SUBMISSIONS_DB_PASSWORD" ;;
    keycloak)    export DB_PASS="$KEYCLOAK_DB_PASSWORD" ;;
  esac
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv name DB_NAME
\getenv user DB_USER
\getenv pass DB_PASS
CREATE ROLE :"user" LOGIN PASSWORD :'pass';
CREATE DATABASE :"name" OWNER :"user";
REVOKE ALL ON DATABASE :"name" FROM PUBLIC;
SQL
done
