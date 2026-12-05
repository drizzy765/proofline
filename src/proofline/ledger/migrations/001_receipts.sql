-- Append-only receipt chain. UPDATE and DELETE abort.
CREATE TABLE IF NOT EXISTS receipts (
  run_id TEXT NOT NULL,
  seq INTEGER NOT NULL,
  receipt_json TEXT NOT NULL,
  entry_hash TEXT NOT NULL,
  PRIMARY KEY (run_id, seq)
);

CREATE TRIGGER IF NOT EXISTS receipts_no_update
BEFORE UPDATE ON receipts
BEGIN
  SELECT RAISE(ABORT, 'receipts are append-only');
END;

CREATE TRIGGER IF NOT EXISTS receipts_no_delete
BEFORE DELETE ON receipts
BEGIN
  SELECT RAISE(ABORT, 'receipts are append-only');
END;
