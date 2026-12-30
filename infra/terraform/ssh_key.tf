resource "hcloud_ssh_key" "main" {
  name       = "k3s-stemdeck"
  public_key = file("~/.ssh/k3s-stemdeck.pub")
}