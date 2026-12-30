resource "hcloud_server" "node" {
  for_each = local.nodes

  name        = each.key
  image       = "ubuntu-26.04"
  server_type = each.value.server_type
  location    = "hel1"
  labels = {
    role = each.value.role
  }
  ssh_keys = [hcloud_ssh_key.main.id]

  public_net {
    ipv4_enabled = true
    ipv6_enabled = true
  }

  network {
    subnet_id = hcloud_network_subnet.network_subnet.id
    ip        = each.value.ip
  }

  firewall_ids = [hcloud_firewall.windhelm.id]
}