{{/* Pod settings required by the "restricted" Pod Security Standard. Argument: uid */}}
{{- define "ctf.podSecurity" -}}
runAsNonRoot: true
runAsUser: {{ . }}
runAsGroup: {{ . }}
fsGroup: {{ . }}
fsGroupChangePolicy: OnRootMismatch
seccompProfile: { type: RuntimeDefault }
{{- end }}

{{- define "ctf.containerSecurity" -}}
allowPrivilegeEscalation: false
capabilities: { drop: [ALL] }
{{- end }}

{{/* Environment variable read from the Secret. Arguments: list root NAME KEY */}}
{{- define "ctf.secretEnv" -}}
{{- $root := index . 0 -}}
- name: {{ index . 1 }}
  valueFrom:
    secretKeyRef: { name: {{ $root.Values.existingSecret }}, key: {{ index . 2 }} }
{{- end }}

{{/* Database connection of a service. Arguments: list root service */}}
{{- define "ctf.databaseEnv" -}}
{{- $service := index . 1 -}}
{{ include "ctf.secretEnv" (list (index . 0) "DB_PASSWORD" (printf "%s_DB_PASSWORD" (upper $service))) }}
- name: DATABASE_URL
  value: postgresql+psycopg://{{ $service }}_user:$(DB_PASSWORD)@postgres/{{ $service }}_db
{{- end }}
