# k3s-stemdeck

[StemDeck](https://github.com/stemdeckapp/stemdeck) on a k3s cluster at Hetzner Cloud. StemDeck finds the BPM and key of a song and isolates the vocals.

The cluster has three small servers: one control node and two workers. Their types and addresses are in [`nodes.tf`](infra/terraform/nodes.tf).

| Folder | Purpose |
|---|---|
| `infra/terraform` | Creates the servers, the network and the firewall |
| `ansible` | Installs k3s and the shared folder |
| `k8s` | Runs StemDeck in the cluster |

## Start

You need Terraform, Ansible with the `hetzner.hcloud` collection, `kubectl`, and:

- `.env` with `HCLOUD_TOKEN=...`
- `infra/terraform/terraform.tfvars` with `my_ip = "YOUR_IP/32"`
- an SSH key at `~/.ssh/k3s-stemdeck`

Run everything in one terminal, from the root of the repo.

```bash
set -a; source .env; set +a

# 1. Create the servers
cd infra/terraform
terraform init
terraform apply

# 2. Wait a minute, then check that enp7s0 has a 10.10.10.x address on each server
cd ../../ansible
ansible all -a "ip -br addr show enp7s0"
# If it is DOWN on a server: ansible SERVER -m reboot

# 3. Install k3s and the shared folder
ansible-playbook site.yaml

# 4. Connect kubectl
CONTROL_IP=$(ansible-inventory --host control 2>/dev/null | grep -oP '"ansible_host": "\K[^"]+')
(umask 077; ssh -i ~/.ssh/k3s-stemdeck root@$CONTROL_IP cat /etc/rancher/k3s/k3s.yaml \
  | sed "s/127.0.0.1/$CONTROL_IP/" > ~/.kube/k3s-stemdeck.yaml)
export KUBECONFIG=~/.kube/k3s-stemdeck.yaml
kubectl get nodes

# 5. Start StemDeck
cd ..
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl rollout status -n stemdeck deployment/app

# 6. Open http://localhost:8000 while this runs
kubectl port-forward -n stemdeck service/app 8000:8000
```

## Finish

This also deletes all songs. Afterwards, check the Hetzner Console for leftovers.

```bash
cd infra/terraform
terraform destroy
```

## Tested

On the real servers, on 30 December 2026:

- **Complete run:** all steps above, from the empty project to a separated song, then `terraform destroy`.
- **Second playbook run:** `changed=0` on all servers.
- **Deleted pod:** Kubernetes started a new one, and the song was still there.
- **Worker switched off:** after about 5 minutes, StemDeck started on the other worker, and the song was still there. The worker joined the cluster again by itself when it was switched on.

Problem found: at the first start, the private network card was off on both workers. A restart fixed it.

Not tested: a failure of the control node, which holds all the songs.
