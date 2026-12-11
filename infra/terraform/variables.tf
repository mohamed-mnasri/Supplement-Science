variable "kubeconfig" {
  type    = string
  default = "~/.kube/config"
}

variable "kube_context" {
  type    = string
  default = "kind-supsci"
}

variable "image" {
  description = "Locally built image, loaded into kind with `kind load docker-image`."
  type        = string
  default     = "supsci-app:local"
}

# Reached from the pod through Docker Desktop's host gateway (checked from inside the cluster).
variable "host_gateway" {
  type    = string
  default = "host.docker.internal"
}

variable "postgres_port" {
  type    = number
  default = 55432
}

variable "postgres_db" {
  type    = string
  default = "supsci"
}

variable "postgres_user" {
  type    = string
  default = "supsci"
}

# Never committed: pass it as TF_VAR_postgres_password (see docs/deployment.md).
variable "postgres_password" {
  type      = string
  sensitive = true
}
