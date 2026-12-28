package main

import (
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"log"
	"mime/multipart"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"slices"
	"strings"
	"uuid"

	"github.com/redis/go-redis/v9"

	"windhelm/api/job"
)

// The Python workers use the same Redis names.
const (
	lightQueue      = "jobs:light"
	statusKeyPrefix = "song:"
	errorSuffix     = ":error"
)

// Each upload gets one job of each type.
var lightJobs = []string{"bpm", "key"}

// The extension only finds honest mistakes early. The worker proves that the file is audio when it decodes it.
var allowedExtensions = []string{".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aiff"}

type server struct {
	redis     *redis.Client
	dataDir   string
	maxUpload int64
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /songs", s.upload)
	mux.HandleFunc("GET /songs/{song_id}", s.status)
	return mux
}

func (s *server) upload(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, s.maxUpload)

	file, err := filePart(r)
	if err != nil {
		refuseUpload(w, err)
		return
	}
	extension := strings.ToLower(filepath.Ext(file.FileName()))
	if !slices.Contains(allowedExtensions, extension) {
		http.Error(w, "file type must be one of: "+strings.Join(allowedExtensions, " "), http.StatusBadRequest)
		return
	}

	// Only the extension comes from the user, so a file name cannot change the storage path.
	songID := uuid.New().String()
	input := path.Join("songs", songID, "input"+extension)
	songDir := filepath.Join(s.dataDir, "songs", songID)

	if err := saveFile(filepath.Join(s.dataDir, input), file); err != nil {
		removeSong(songDir)
		refuseUpload(w, err)
		return
	}
	if err := s.queueJobs(r, songID, input); err != nil {
		removeSong(songDir)
		log.Printf("queue jobs for song %s: %v", songID, err)
		http.Error(w, "the job queue is not available, try again later", http.StatusServiceUnavailable)
		return
	}

	writeJSON(w, http.StatusAccepted, map[string]string{"song_id": songID})
}

// filePart reads the form as a stream, so that a large song does not fill the memory.
func filePart(r *http.Request) (*multipart.Part, error) {
	form, err := r.MultipartReader()
	if err != nil {
		return nil, err
	}
	for {
		part, err := form.NextPart()
		if err != nil {
			return nil, err
		}
		if part.FormName() == "file" {
			return part, nil
		}
	}
}

// saveFile renames the file at the end, so that a crash cannot leave a partial file that looks complete.
func saveFile(name string, content io.Reader) error {
	if err := os.MkdirAll(filepath.Dir(name), 0o755); err != nil {
		return err
	}
	temporary := name + ".tmp"
	f, err := os.Create(temporary)
	if err != nil {
		return err
	}
	defer f.Close()

	if _, err := io.Copy(f, content); err != nil {
		return err
	}
	// Without Sync, a power failure after the rename could lose the content.
	if err := f.Sync(); err != nil {
		return err
	}
	if err := f.Close(); err != nil {
		return err
	}
	return os.Rename(temporary, name)
}

func removeSong(dir string) {
	if err := os.RemoveAll(dir); err != nil {
		log.Printf("remove %s: %v", dir, err)
	}
}

// queueJobs uses one transaction, so that a job never exists without its status, or a status without its job.
func (s *server) queueJobs(r *http.Request, songID, input string) error {
	_, err := s.redis.TxPipelined(r.Context(), func(tx redis.Pipeliner) error {
		for _, jobType := range lightJobs {
			message, err := json.Marshal(job.New(songID, jobType, input))
			if err != nil {
				return err
			}
			tx.HSet(r.Context(), statusKeyPrefix+songID, jobType, "queued")
			tx.XAdd(r.Context(), &redis.XAddArgs{Stream: lightQueue, Values: []any{"job", message}})
		}
		return nil
	})
	return err
}

// refuseUpload separates mistakes in the request from faults in our storage. It logs our faults and hides the details from the user.
func refuseUpload(w http.ResponseWriter, err error) {
	var tooLarge *http.MaxBytesError
	var storageFault *fs.PathError
	var renameFault *os.LinkError
	switch {
	case errors.As(err, &tooLarge):
		http.Error(w, "file is too large", http.StatusRequestEntityTooLarge)
	case errors.As(err, &storageFault), errors.As(err, &renameFault):
		log.Printf("save song: %v", err)
		http.Error(w, "cannot save the file", http.StatusInternalServerError)
	default:
		http.Error(w, `send the song as form field "file"`, http.StatusBadRequest)
	}
}

// writeJSON encodes before it sends the status code, so that an encoding error can still become a 500.
func writeJSON(w http.ResponseWriter, code int, value any) {
	body, err := json.Marshal(value)
	if err != nil {
		log.Printf("encode response: %v", err)
		http.Error(w, "internal error", http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	w.Write(append(body, '\n'))
}
