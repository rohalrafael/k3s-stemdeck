locals {
  nodes = {
    control = { role = "server", server_type = "cpx22", ip = "10.10.10.10" }
    worker-1   = { role = "agent", server_type = "cpx22", ip = "10.10.10.11" }
    worker-2   = { role = "agent", server_type = "cpx22", ip = "10.10.10.12" }
  }
}