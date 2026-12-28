variable "ssh_public_key" {
  description = "Path of the public key that can log into the nodes"
  type        = string
  default     = "~/.ssh/windhelm_cluster.pub"
}

resource "libvirt_cloudinit_disk" "init" {
  for_each = local.nodes

  name = "windhelm-${each.key}-init"

  user_data = <<-EOF
    #cloud-config
    ssh_authorized_keys:
      - ${trimspace(file(pathexpand(var.ssh_public_key)))}
  EOF

  meta_data = yamlencode({
    instance-id    = each.key
    local-hostname = each.key
  })

  network_config = <<-EOF
    version: 2
    ethernets:
      main:
        match:
          name: "en*"
        addresses: ["${each.value.ip}/24"]
        routes:
          - to: default
            via: 10.10.10.1
        nameservers:
          addresses: [10.10.10.1]
  EOF
}

resource "libvirt_volume" "init" {
  for_each = local.nodes

  name = "windhelm-${each.key}-init.iso"
  pool = "default"
  create = {
    content = {
      url = libvirt_cloudinit_disk.init[each.key].path
    }
  }
}