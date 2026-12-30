locals {
  nodes = {
    control = { role = "server", server_type = "cpx22", ip = "10.10.10.10" }
    light   = { role = "agent", server_type = "cpx22", ip = "10.10.10.11" }
    heavy   = { role = "agent", server_type = "cpx32", ip = "10.10.10.12" }
  }
}