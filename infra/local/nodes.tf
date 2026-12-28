# The laptop sizes are start values. Measure and adjust them.
locals {
  nodes = {
    control = { vcpu = 2, memory_gib = 2, ip = "10.10.10.10" }
    light   = { vcpu = 2, memory_gib = 2, ip = "10.10.10.11" }
    # The vocals worker (phase 3) needs more memory.
    heavy = { vcpu = 4, memory_gib = 2, ip = "10.10.10.12" }
  }
}
