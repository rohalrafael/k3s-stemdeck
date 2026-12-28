package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

type songStatus struct {
	SongID string               `json:"song_id"`
	Jobs   map[string]jobStatus `json:"jobs"`
}

type jobStatus struct {
	Status string `json:"status"`
	// Result is the content of the worker's result file, passed on without a change.
	Result json.RawMessage `json:"result,omitempty"`
	Error  string          `json:"error,omitempty"`
}

func (s *server) status(w http.ResponseWriter, r *http.Request) {
	songID := r.PathValue("song_id")
	fields, err := s.redis.HGetAll(r.Context(), statusKeyPrefix+songID).Result()
	if err != nil {
		log.Printf("read status of song %s: %v", songID, err)
		http.Error(w, "the job status is not available, try again later", http.StatusServiceUnavailable)
		return
	}
	// This check also protects the storage path below: only an ID that the API made can pass it.
	if len(fields) == 0 {
		http.Error(w, "unknown song", http.StatusNotFound)
		return
	}

	jobs := map[string]jobStatus{}
	for name, value := range fields {
		if strings.HasSuffix(name, errorSuffix) {
			continue
		}
		j := jobStatus{Status: value}
		switch j.Status {
		case "failed":
			j.Error = fields[name+errorSuffix]
		case "done":
			j.Result, err = os.ReadFile(filepath.Join(s.dataDir, "songs", songID, name+".json"))
			if err != nil {
				log.Printf("read result: %v", err)
				http.Error(w, "cannot read the result", http.StatusInternalServerError)
				return
			}
		}
		jobs[name] = j
	}
	writeJSON(w, http.StatusOK, songStatus{SongID: songID, Jobs: jobs})
}
