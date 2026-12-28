# Infrastructure

**This is the plan.** The cluster does not exist yet. Today, the API, Redis and the light worker run on one computer with `compose.yaml`.

```
     ┌──────────────┐                   ┌───────┐
     │  CLOUDFLARE  │◀─ HTTPS, LOGIN ───│  YOU  │░
     │  ACCESS      │░                  └───────┘░
     └───────┬──────┘░                   ░░░░░░░░░
      ░░░░░░░│░░░░░░░░
             │
             │
             │
             │ TUNNEL
┌┄┄┄┄┄┄┄┄┄┄┄┄│ PRIVATE NETWORK, K3S CLUSTER ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
┆            │                                                                                    ┆
┆  ┌┄ LIGHT ┄│┄┄┄┄┄┄┄┄┄┐              ┌┄ CONTROL ┄┄┄┄┄┄┄┄┄┄┄┄┐                                    ┆
┆  ┆         ▼         ┆              ┆                      ┆                                    ┆
┆  ┆  ┌────────────┐   ┆              ┆  ┌───────────────┐   ┆              ┌┄ HEAVY ┄┄┄┄┄┄┄┄┄┄┐  ┆
┆  ┆┌─│  API       │────── ADD JOB ─────▶│  REDIS        │░  ┆              ┆                  ┆  ┆
┆  ┆│ └────────────┘░  ┆              ┆  │  2 QUEUES,    │░  ┆              ┆  ┌───────────┐   ┆  ┆
┆  ┆│  ░░░░░░░░░░░░░░  ┆              ┆  │  STATUS       │░  ┆              ┆  │           │░  ┆  ┆
┆  ┆│                  ┆              ┆  │               │░  ┆              ┆  │  VOCALS   │░  ┆  ┆
┆  ┆│ ┌────────────┐   ┆              ┆  │               │░  ┆              ┆  │  WORKER   │░  ┆  ┆
┆  ┆│ │  WORKERS   │◀──── TAKE JOB ──────│               │───── TAKE JOB ─────▶│           │░  ┆  ┆
┆  ┆│ │  BPM, KEY  │░  ┆              ┆  └───────────────┘░  ┆              ┆  │           │░  ┆  ┆
┆  ┆│ │  1-6 PODS  │░  ┆              ┆   ░░░░░░░░░░░░░░░░░  ┆              ┆  │           │░  ┆  ┆
┆  ┆│ │            │░  ┆              ┆                      ┆              ┆  │           │░  ┆  ┆
┆  ┆│ │            │░  ┆              ┆  ┌───────────────┐   ┆              ┆  │           │░  ┆  ┆
┆  ┆│ │            │─────── FILES ──────▶│  NFS          │◀────── FILES ───────│           │░  ┆  ┆
┆  ┆│ └────────────┘░  ┆              ┆  │  SONGS,       │░  ┆              ┆  └───────────┘░  ┆  ┆
┆  ┆│  ░░░░░░░░░░░░░░  ┆              ┆  │  RESULTS      │░  ┆              ┆   ░░░░░░░░░░░░░  ┆  ┆
┆  └│┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘              ┆  │               │░  ┆              └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘  ┆
┆   │                                 ┆  │               │░  ┆                                    ┆
┆   └────────────── FILES ──────────────▶│               │░  ┆                                    ┆
┆                                     ┆  └───────────────┘░  ┆                                    ┆
┆                                     ┆   ░░░░░░░░░░░░░░░░░  ┆                                    ┆
┆                                     ┆                      ┆                                    ┆
┆                                     ┆  ┌───────────────┐   ┆                                    ┆
┆                                     ┆  │  PROMETHEUS,  │░  ┆                                    ┆
┆                                     ┆  │  GRAFANA      │░  ┆                                    ┆
┆                                     ┆  └───────────────┘░  ┆                                    ┆
┆                                     ┆   ░░░░░░░░░░░░░░░░░  ┆                                    ┆
┆                                     └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘                                    ┆
└┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
```

`FILES` arrows go in both directions: the API and the workers read and write on the same storage.

## Nodes

| Node | Runs | Server at Hetzner |
|---|---|---|
| `control` | k3s server, Redis, NFS, Prometheus, Grafana | CPX22: 2 vCPU, 4 GB |
| `light` | API, BPM and key workers | CPX22: 2 vCPU, 4 GB |
| `heavy` | Vocals worker | CPX32: 4 vCPU, 8 GB |

Terraform makes the servers and Ansible installs k3s. The same Ansible playbook also sets up three virtual machines on a laptop.

## How a job moves

1. The API saves the song on NFS.
2. In one Redis transaction, it sets the status to `queued` and adds a job to a queue.
3. A free worker takes the job and reads the song from NFS.
4. The worker saves the result on NFS.
5. In one Redis transaction, it sets the status to `done` and acknowledges the job.

## Design choices

- **Two queues.** Vocals need much more time than BPM and key. With one queue, slow jobs would block fast ones.
- **Redis Streams.** Redis keeps a job until a worker acknowledges it. If a worker dies, another worker takes its job.
- **Jobs can run twice.** Workers write to a temporary file and rename it, so a second run replaces the result without damage.
- **Separate nodes.** Node labels put the vocals worker on `heavy`, so it cannot take CPU time from the API.
- **Scaling.** Only the light workers scale, from 1 to 6 pods, on CPU use. More vocals workers on one node would share the same CPU.

## Network

- The nodes talk to each other on a private network.
- The firewall opens only SSH (22) and the Kubernetes API (6443), and only for one IP address.
- The upload API has no open port. Cloudflare Tunnel connects it from the inside, and Cloudflare Access asks for a login first.

## Known limits

- **`control` is a single point of failure.** It holds the k3s server, Redis and NFS. If it stops, no jobs run until it is back.
- **A dead node is noticed slowly.** By default, Kubernetes waits about 5 minutes before it moves the pods to another node.
- **Only one vocals worker.** If `heavy` stops, vocals jobs wait in the queue.
