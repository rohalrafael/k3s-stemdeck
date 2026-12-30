resource "hcloud_firewall" "cluster" {
  name = "k3s-stemdeck"

  rule {
    description = "SSH"
    direction   = "in"
    protocol    = "tcp"
    port        = "22"
    source_ips  = [var.my_ip]
  }

  rule {
    description = "Kubernetes API"
    direction   = "in"
    protocol    = "tcp"
    port        = "6443"
    source_ips  = [var.my_ip]
  }
}