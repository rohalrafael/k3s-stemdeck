resource "hcloud_ssh_key" "main" {
  name       = "k3s-stemdeck"
  public_key = file("~/.ssh/windhelm_cluster.pub")
}