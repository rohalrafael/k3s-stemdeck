resource "hcloud_ssh_key" "main" {
  name       = "windhelm-cluster-ssh"
  public_key = file("~/.ssh/windhelm_cluster.pub")
}