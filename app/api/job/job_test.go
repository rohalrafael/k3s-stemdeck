package job

import (
	"encoding/json"
	"os"
	"reflect"
	"testing"
)

// The Python workers test against the same file, so the two sides cannot drift apart.
const exampleFile = "../../testdata/job_v1.json"

func TestJobMatchesSharedExample(t *testing.T) {
	want, err := os.ReadFile(exampleFile)
	if err != nil {
		t.Fatal(err)
	}

	got, err := json.Marshal(New(
		"0b9f6c1e-5d0a-4c53-9a53-3f1f6f0f7a11",
		"bpm",
		"songs/0b9f6c1e-5d0a-4c53-9a53-3f1f6f0f7a11/input.wav",
	))
	if err != nil {
		t.Fatal(err)
	}

	if !reflect.DeepEqual(decode(t, got), decode(t, want)) {
		t.Errorf("message does not match %s\ngot:  %s\nwant: %s", exampleFile, got, want)
	}
}

// decode makes the comparison independent of spaces and field order.
func decode(t *testing.T, data []byte) map[string]any {
	t.Helper()
	var fields map[string]any
	if err := json.Unmarshal(data, &fields); err != nil {
		t.Fatal(err)
	}
	return fields
}
