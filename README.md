# Song analyser

Upload a song and get its BPM and its key. The isolated vocals are planned.

The infrastructure is the main part of this project: a small k3s cluster with job queues, shared storage and monitoring. See [k8s/README.md](k8s/README.md) for the design.

## Run it

You need Docker with Compose. Kubernetes is not necessary.

```sh
docker compose up --build
```

In a second terminal, upload a song. The answer contains a `song_id`.

```sh
curl -F file=@song.mp3 localhost:8080/songs
```

Ask for the result with that ID:

```sh
curl localhost:8080/songs/<song_id>
```

`docker compose down` stops everything and keeps the songs. Add `-v` to delete them too.
