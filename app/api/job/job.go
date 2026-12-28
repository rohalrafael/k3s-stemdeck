// Package job defines the message that the API sends to the workers.
package job

// Increase version when a change to the message would break an older worker.
const version = 1

type Job struct {
	Version int    `json:"version"`
	SongID  string `json:"song_id"`
	Type    string `json:"type"`
	// Input is relative to the shared storage folder, because the mount point can differ between containers.
	Input string `json:"input"`
}

func New(songID, jobType, input string) Job {
	return Job{Version: version, SongID: songID, Type: jobType, Input: input}
}
