# k3s-stemdeck

[StemDeck](https://github.com/stemdeckapp/stemdeck) on a k3s cluster at Hetzner Cloud. StemDeck finds the BPM and key of a song and isolates the vocals.

The cluster has three small servers: one control node and two workers. Their types and addresses are in [`nodes.tf`](infra/terraform/nodes.tf).

| Folder | Purpose |
|---|---|
| `infra/terraform` | Creates the servers, the network and the firewall |
| `ansible` | Installs k3s and the shared folder |
| `k8s` | Runs StemDeck in the cluster |
