// The API accepts songs and puts analysis jobs in the queue.
package main

import (
	"cmp"
	"log"
	"net/http"
	"os"
	"strconv"
	"time"

	"github.com/redis/go-redis/v9"
)

func main() {
	maxUploadMB, err := strconv.ParseInt(setting("MAX_UPLOAD_MB", "100"), 10, 64)
	if err != nil {
		log.Fatalf("MAX_UPLOAD_MB: %v", err)
	}
	s := &server{
		redis: redis.NewClient(&redis.Options{
			Addr:     setting("REDIS_ADDR", "localhost:6379"),
			Password: os.Getenv("REDIS_PASSWORD"),
		}),
		dataDir:   setting("DATA_DIR", "data"),
		maxUpload: maxUploadMB * 1_000_000,
	}

	// Go has no time limits by default, so slow clients could keep connections open forever.
	httpServer := &http.Server{
		// Only this computer can connect, unless a container setting changes it.
		Addr:              setting("LISTEN_ADDR", "127.0.0.1:8080"),
		Handler:           s.routes(),
		ReadHeaderTimeout: 10 * time.Second,
		ReadTimeout:       5 * time.Minute,
		// This time includes the upload, so it must be longer than ReadTimeout.
		WriteTimeout: 6 * time.Minute,
		IdleTimeout:  time.Minute,
	}
	log.Printf("listening on %s", httpServer.Addr)
	log.Fatal(httpServer.ListenAndServe())
}

func setting(name, fallback string) string {
	return cmp.Or(os.Getenv(name), fallback)
}
