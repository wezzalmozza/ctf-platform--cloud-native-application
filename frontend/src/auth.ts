import Keycloak from "keycloak-js";

// Same origin as the app: Traefik routes /auth to Keycloak.
export const keycloak = new Keycloak({
  url: `${window.location.origin}/auth`,
  realm: "ctf",
  clientId: "ctf-frontend",
});

export const initAuth = () =>
  keycloak.init({ onLoad: "check-sso", pkceMethod: "S256", checkLoginIframe: false });

// Only decides what to display: the services check the role themselves.
export const isAdmin = () => keycloak.hasRealmRole("admin");
