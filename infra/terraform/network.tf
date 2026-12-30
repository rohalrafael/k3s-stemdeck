resource "hcloud_network" "cluster" {
  name     = "windhelm"
  ip_range = "10.10.10.0/24"
}

resource "hcloud_network_subnet" "network_subnet" {
  type         = "cloud"
  network_id   = hcloud_network.cluster.id
  network_zone = "eu-central"
  ip_range     = "10.10.10.0/24"
}