resource "libvirt_domain" "node" {
  for_each = local.nodes

  name        = "windhelm-${each.key}"
  type        = "kvm"
  vcpu        = each.value.vcpu
  memory      = each.value.memory_gib
  memory_unit = "GiB"
  running     = true

  os = {
    type         = "hvm"
    type_arch    = "x86_64"
    type_machine = "q35"
  }
  cpu = {
    mode = "host-passthrough"
  }
  features = {
    acpi = true
  }

  devices = {
    disks = [
      {
        source = {
          file = {
            file = libvirt_volume.disk[each.key].path
          }
        }
        target = {
          dev = "vda"
          bus = "virtio"
        }
        driver = {
          type = "qcow2"
        }
      },
      {
        device = "cdrom"
        source = {
          file = {
            file = libvirt_volume.init[each.key].path
          }
        }
        target = {
          dev = "sda"
          bus = "sata"
        }
    }]

    interfaces = [
      {
        model = {
          type = "virtio"
        }
        source = {
          network = {
            network = libvirt_network.cluster.name
          }
        }
    }]

    consoles = [{
      target = {
        type = "serial"
      }
    }]
  }
}