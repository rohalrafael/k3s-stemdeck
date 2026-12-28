terraform {
  required_version = ">= 1.17"

  required_providers {
    libvirt = {
      source = "dmacvicar/libvirt"
      # Exact version: 0.9 is a rewrite, and its fields can still change between releases.
      version = "0.9.9"
    }
  }
}

provider "libvirt" {
  uri = "qemu:///system"
}
