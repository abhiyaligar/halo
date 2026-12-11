"""Shared cluster constants for the K8s SRE fault package."""

NAMESPACE = "prod-app"
DEPLOYMENT = "web-api"
CONFIGMAP_APP = "app-config"
CONFIGMAP_NGINX = "nginx-config"
SECRET_APP = "app-secret"
SERVICE_ACCOUNT = "web-sa"
SERVICE = "web-api-svc"
SERVICE_CANARY = "web-api-canary"
NODE_PORT = 30080
IMAGE = "nginx:1.25-alpine"
BUSYBOX = "busybox:1.36"
DIFFICULTY_ORDER = ("easy", "mid", "hard", "insane")
