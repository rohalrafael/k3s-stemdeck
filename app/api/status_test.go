package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"uuid"
)

func get(s *server, path string) *httptest.ResponseRecorder {
	rec := httptest.NewRecorder()
	s.routes().ServeHTTP(rec, httptest.NewRequest("GET", path, nil))
	return rec
}

// setStatus writes the same Redis fields as a worker.
func setStatus(t *testing.T, s *server, songID string, fields ...string) {
	t.Helper()
	if err := s.redis.HSet(t.Context(), "song:"+songID, fields).Err(); err != nil {
		t.Fatalf("is the test Redis running? %v", err)
	}
}

// saveResult writes the same file as a worker.
func saveResult(t *testing.T, s *server, songID, fileName, content string) {
	t.Helper()
	dir := filepath.Join(s.dataDir, "songs", songID)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, fileName), []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
}

func checkResponse(t *testing.T, rec *httptest.ResponseRecorder, want string) {
	t.Helper()
	if rec.Code != http.StatusOK {
		t.Fatalf("got status %d, want 200: %s", rec.Code, rec.Body)
	}
	if got := rec.Header().Get("Content-Type"); got != "application/json" {
		t.Errorf("got content type %q", got)
	}
	if got := rec.Body.String(); got != want+"\n" {
		t.Errorf("got:  %swant: %s", got, want)
	}
}

func TestStatusAfterUploadIsQueued(t *testing.T) {
	s := newTestServer(t, testRedisAddr)
	body, contentType := form(t, "file", "song.wav", "audio bytes")
	var uploaded struct {
		SongID string `json:"song_id"`
	}
	if err := json.Unmarshal(post(s, body, contentType).Body.Bytes(), &uploaded); err != nil {
		t.Fatal(err)
	}

	rec := get(s, "/songs/"+uploaded.SongID)

	checkResponse(t, rec, `{"song_id":"`+uploaded.SongID+`","jobs":{"bpm":{"status":"queued"},"key":{"status":"queued"}}}`)
}

func TestStatusShowsResultAndError(t *testing.T) {
	s := newTestServer(t, testRedisAddr)
	songID := uuid.New().String()
	setStatus(t, s, songID, "bpm", "done", "key", "failed", "key:error", "cannot read audio")
	saveResult(t, s, songID, "bpm.json", `{"bpm": 124.0}`)

	rec := get(s, "/songs/"+songID)

	checkResponse(t, rec, `{"song_id":"`+songID+`","jobs":{`+
		`"bpm":{"status":"done","result":{"bpm":124.0}},`+
		`"key":{"status":"failed","error":"cannot read audio"}}}`)
}

// A job can run twice: it can fail first and then succeed.
func TestStatusHidesOldErrorAfterSuccess(t *testing.T) {
	s := newTestServer(t, testRedisAddr)
	songID := uuid.New().String()
	setStatus(t, s, songID, "bpm", "done", "bpm:error", "old error")
	saveResult(t, s, songID, "bpm.json", `{"bpm": 124.0}`)

	rec := get(s, "/songs/"+songID)

	checkResponse(t, rec, `{"song_id":"`+songID+`","jobs":{"bpm":{"status":"done","result":{"bpm":124.0}}}}`)
}

func TestStatusErrors(t *testing.T) {
	s := newTestServer(t, testRedisAddr)
	missingResult := uuid.New().String()
	setStatus(t, s, missingResult, "bpm", "done")
	brokenResult := uuid.New().String()
	setStatus(t, s, brokenResult, "bpm", "done")
	saveResult(t, s, brokenResult, "bpm.json", `{"bpm": 12`)

	tests := []struct {
		name   string
		server *server
		songID string
		want   int
	}{
		{"unknown song", s, uuid.New().String(), http.StatusNotFound},
		{"path in song ID", s, "..%2F..%2Fsecret", http.StatusNotFound},
		{"done but no result file", s, missingResult, http.StatusInternalServerError},
		{"result file is not valid JSON", s, brokenResult, http.StatusInternalServerError},
		{"no Redis", newTestServer(t, "localhost:1"), uuid.New().String(), http.StatusServiceUnavailable},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if rec := get(tt.server, "/songs/"+tt.songID); rec.Code != tt.want {
				t.Errorf("got status %d, want %d: %s", rec.Code, tt.want, rec.Body)
			}
		})
	}
}
