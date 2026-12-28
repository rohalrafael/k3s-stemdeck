resource "libvirt_volume" "ubuntu" {
  name = "windhelm-ubuntu-26.04.qcow2"
  pool = "default"

  target = {
    format = {
      type = "qcow2"
    }
  }
  create = {
    content = {
      url = "https://cloud-images.ubuntu.com/releases/26.04/release-20261212/ubuntu-26.04-server-cloudimg-amd64.img"
    }
  }
}

resource "libvirt_volume" "disk" {
  for_each = local.nodes

  name     = "windhelm-${each.key}.qcow2"
  pool     = "default"
  capacity = 20 * 1024 * 1024 * 1024

  target = {
    format = {
      type = "qcow2"
    }
  }
  backing_store = {
    path = libvirt_volume.ubuntu.path
    format = {
      type = "qcow2"
    }
  }
}