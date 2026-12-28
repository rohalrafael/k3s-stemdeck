package main

import (
	"bytes"
	"encoding/json"
	"io/fs"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/redis/go-redis/v9"

	"windhelm/api/job"
)

// The tests use a real Redis, because the transaction and the stream are what we want to test.
// Start it with: docker run --rm -d --name windhelm-test-redis -p 127.0.0.1:6390:6379 redis:8.12.2
const testRedisAddr = "localhost:6390"

const testMaxUpload = 1024

func newTestServer(t *testing.T, redisAddr string) *server {
	t.Helper()
	client := redis.NewClient(&redis.Options{Addr: redisAddr})
	t.Cleanup(func() { client.Close() })
	return &server{redis: client, dataDir: t.TempDir(), maxUpload: testMaxUpload}
}

func form(t *testing.T, field, fileName, content string) (body []byte, contentType string) {
	t.Helper()
	var buf bytes.Buffer
	mw := multipart.NewWriter(&buf)
	part, err := mw.CreateFormFile(field, fileName)
	if err != nil {
		t.Fatal(err)
	}
	part.Write([]byte(content))
	mw.Close()
	return buf.Bytes(), mw.FormDataContentType()
}

func post(s *server, body []byte, contentType string) *httptest.ResponseRecorder {
	req := httptest.NewRequest("POST", "/songs", bytes.NewReader(body))
	req.Header.Set("Content-Type", contentType)
	rec := httptest.NewRecorder()
	s.routes().ServeHTTP(rec, req)
	return rec
}

func savedFiles(t *testing.T, s *server) []string {
	t.Helper()
	var files []string
	err := filepath.WalkDir(s.dataDir, func(path string, d fs.DirEntry, err error) error {
		if err == nil && !d.IsDir() {
			files = append(files, path)
		}
		return err
	})
	if err != nil {
		t.Fatal(err)
	}
	return files
}

func queueLength(t *testing.T, s *server) int64 {
	t.Helper()
	n, err := s.redis.XLen(t.Context(), "jobs:light").Result()
	if err != nil {
		t.Fatalf("is the test Redis running? %v", err)
	}
	return n
}

func TestUploadSavesSongAndQueuesJobs(t *testing.T) {
	s := newTestServer(t, testRedisAddr)
	before := queueLength(t, s)

	// The path and the capital letters must not reach the storage path.
	body, contentType := form(t, "file", "../../My Song.WAV", "audio bytes")
	rec := post(s, body, contentType)

	if rec.Code != http.StatusAccepted {
		t.Fatalf("got status %d, want 202: %s", rec.Code, rec.Body)
	}
	var response struct {
		SongID string `json:"song_id"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &response); err != nil {
		t.Fatal(err)
	}

	input := "songs/" + response.SongID + "/input.wav"
	files := savedFiles(t, s)
	if len(files) != 1 || files[0] != filepath.Join(s.dataDir, input) {
		t.Fatalf("got files %v, want only %s", files, input)
	}
	if content, _ := os.ReadFile(files[0]); string(content) != "audio bytes" {
		t.Errorf("got content %q", content)
	}

	status, err := s.redis.HGetAll(t.Context(), "song:"+response.SongID).Result()
	if err != nil || len(status) != 2 || status["bpm"] != "queued" || status["key"] != "queued" {
		t.Errorf("got status %v (error %v), want bpm and key queued", status, err)
	}

	if added := queueLength(t, s) - before; added != 2 {
		t.Fatalf("got %d new jobs, want 2", added)
	}
	entries, err := s.redis.XRevRangeN(t.Context(), "jobs:light", "+", "-", 2).Result()
	if err != nil {
		t.Fatal(err)
	}
	for i, jobType := range []string{"key", "bpm"} { // The newest job comes first.
		var got job.Job
		if err := json.Unmarshal([]byte(entries[i].Values["job"].(string)), &got); err != nil {
			t.Fatal(err)
		}
		if want := job.New(response.SongID, jobType, input); got != want {
			t.Errorf("got job %+v, want %+v", got, want)
		}
	}
}

func TestUploadRefusesBadRequest(t *testing.T) {
	good, goodType := form(t, "file", "song.wav", "audio bytes")
	wrongExtension, wrongExtensionType := form(t, "file", "song.pdf", "audio bytes")
	wrongField, wrongFieldType := form(t, "other", "song.wav", "audio bytes")
	large, largeType := form(t, "file", "song.wav", strings.Repeat("x", testMaxUpload+1))

	tests := []struct {
		name        string
		body        []byte
		contentType string
		want        int
	}{
		{"unknown file type", wrongExtension, wrongExtensionType, http.StatusBadRequest},
		{"no file field", wrongField, wrongFieldType, http.StatusBadRequest},
		{"not a form", []byte("audio bytes"), "audio/wav", http.StatusBadRequest},
		{"connection lost during upload", good[:len(good)-30], goodType, http.StatusBadRequest},
		{"file too large", large, largeType, http.StatusRequestEntityTooLarge},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			s := newTestServer(t, testRedisAddr)
			before := queueLength(t, s)

			rec := post(s, tt.body, tt.contentType)

			if rec.Code != tt.want {
				t.Errorf("got status %d, want %d: %s", rec.Code, tt.want, rec.Body)
			}
			if files := savedFiles(t, s); len(files) != 0 {
				t.Errorf("files left behind: %v", files)
			}
			if added := queueLength(t, s) - before; added != 0 {
				t.Errorf("got %d new jobs, want 0", added)
			}
		})
	}
}

func TestUploadWithoutRedisDeletesSong(t *testing.T) {
	s := newTestServer(t, "localhost:1") // nothing listens on port 1

	body, contentType := form(t, "file", "song.wav", "audio bytes")
	rec := post(s, body, contentType)

	if rec.Code != http.StatusServiceUnavailable {
		t.Errorf("got status %d, want 503: %s", rec.Code, rec.Body)
	}
	if files := savedFiles(t, s); len(files) != 0 {
		t.Errorf("files left behind: %v", files)
	}
}
