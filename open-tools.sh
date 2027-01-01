#!/bin/bash
pkill -f "kubectl.*port-forward"   # close old tunnels
sleep 1

kubectl -n monitoring port-forward svc/prometheus-grafana 3000:80 &
kubectl -n argocd     port-forward svc/argocd-server 8443:443 &
kubectl -n monitoring port-forward svc/monitoring-prometheus 9090:9090 &
sleep 2

echo
echo "Grafana    : http://localhost:3000/d/ctf-platform"
echo "Pods       : http://localhost:3000/d/ctf-pods"
echo "Argo CD    : https://localhost:8443"
echo "Prometheus : http://localhost:9090/alerts"
echo
echo -n "Grafana (user admin) password : "
kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d; echo
echo -n "Argo CD (user admin) password : "
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo

wait

