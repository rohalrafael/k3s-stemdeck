# Song analyser

Upload a song and get its BPM and its key. The isolated vocals are planned.

The infrastructure is the main part of this project: a small k3s cluster at Hetzner that runs several copies of the app, with shared storage for the songs and results.

## Run it on one computer

You need Docker.

```sh
docker build -t windhelm app
docker run --rm -p 127.0.0.1:8080:8080 windhelm
```

In a second terminal, upload a song. The answer contains the BPM, the key and a `song_id`.

```sh
curl -F file=@song.mp3 localhost:8080/songs
```

Ask for the same result again with that ID:

```sh
curl localhost:8080/songs/<song_id>
```

The songs are deleted when the container stops.
