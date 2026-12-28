resource "libvirt_network" "cluster" {
  name      = "windhelm"
  autostart = true

  forward = {
    mode = "nat"
  }

  ips = [{
    address = "10.10.10.1"
    prefix  = 24
    dhcp = {
      ranges = [{
        start = "10.10.10.100"
        end   = "10.10.10.199"
      }]
    }
  }]
}