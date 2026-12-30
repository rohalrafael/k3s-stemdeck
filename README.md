# k3s-stemdeck

A small k3s cluster at Hetzner, built to learn Terraform, Ansible and Kubernetes. It runs [StemDeck](https://github.com/stemdeckapp/stemdeck), which finds the BPM and key of a song and isolates the vocals.

| Folder | Purpose |
|---|---|
| `infra/terraform` | Creates the servers, the network and the firewall |
| `ansible` | Installs k3s and the shared folder |
| `k8s` | Runs StemDeck in the cluster |
