# The web app on a local kind cluster. PostgreSQL (Docker Compose) and Ollama (Windows host)
# stay where they are; the pod reaches both through the host gateway.

resource "kubernetes_namespace_v1" "supsci" {
  metadata {
    name = "supsci"
  }
}

resource "kubernetes_config_map_v1" "app" {
  metadata {
    name      = "supsci-app"
    namespace = kubernetes_namespace_v1.supsci.metadata[0].name
  }
  data = {
    POSTGRES_HOST = var.host_gateway
    POSTGRES_PORT = tostring(var.postgres_port)
    POSTGRES_DB   = var.postgres_db
    POSTGRES_USER = var.postgres_user
    OLLAMA_URL    = "http://${var.host_gateway}:11434"
  }
}

resource "kubernetes_secret_v1" "db" {
  metadata {
    name      = "supsci-db"
    namespace = kubernetes_namespace_v1.supsci.metadata[0].name
  }
  data = {
    POSTGRES_PASSWORD = var.postgres_password
  }
}

resource "kubernetes_deployment_v1" "app" {
  metadata {
    name      = "supsci-app"
    namespace = kubernetes_namespace_v1.supsci.metadata[0].name
    labels    = { app = "supsci-app" }
  }
  spec {
    replicas = 1
    selector {
      match_labels = { app = "supsci-app" }
    }
    template {
      metadata {
        labels = { app = "supsci-app" }
      }
      spec {
        container {
          name              = "app"
          image             = var.image
          image_pull_policy = "Never" # the image is loaded into kind, not pulled
          port {
            container_port = 8000
          }
          env_from {
            config_map_ref {
              name = kubernetes_config_map_v1.app.metadata[0].name
            }
          }
          env_from {
            secret_ref {
              name = kubernetes_secret_v1.db.metadata[0].name
            }
          }
          resources {
            requests = { cpu = "100m", memory = "256Mi" }
            limits   = { cpu = "1", memory = "768Mi" }
          }
          liveness_probe {
            http_get {
              path = "/healthz"
              port = 8000
            }
            initial_delay_seconds = 10
            period_seconds        = 20
          }
          readiness_probe {
            http_get {
              path = "/readyz"
              port = 8000
            }
            initial_delay_seconds = 5
            period_seconds        = 10
          }
        }
      }
    }
  }
}

resource "kubernetes_service_v1" "app" {
  metadata {
    name      = "supsci-app"
    namespace = kubernetes_namespace_v1.supsci.metadata[0].name
  }
  spec {
    selector = { app = "supsci-app" }
    port {
      port        = 8000
      target_port = 8000
    }
  }
}

output "port_forward" {
  value = "kubectl --context ${var.kube_context} -n supsci port-forward svc/supsci-app 8080:8000"
}
