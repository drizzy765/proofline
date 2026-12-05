-- Canonical response bodies, keyed by the receipt's response_sha256. Append only.
CREATE TABLE IF NOT EXISTS responses (
  response_sha256 TEXT PRIMARY KEY,
  body_json TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS responses_no_update
BEFORE UPDATE ON responses
BEGIN
  SELECT RAISE(ABORT, 'responses are append-only');
END;

CREATE TRIGGER IF NOT EXISTS responses_no_delete
BEFORE DELETE ON responses
BEGIN
  SELECT RAISE(ABORT, 'responses are append-only');
END;
