-- Only successful acceptance decisions are retained. The grant ID has one use.
CREATE TABLE IF NOT EXISTS windows_receipts (
  request_id TEXT PRIMARY KEY NOT NULL,
  recipient_hash TEXT NOT NULL CHECK (length(recipient_hash) = 64),
  accepted_at INTEGER NOT NULL,
  build TEXT NOT NULL CHECK (build IN ('market-x64','market-x86','trades-x64','trades-x86')),
  version TEXT NOT NULL,
  source_commit TEXT NOT NULL,
  filename TEXT NOT NULL,
  package_sha256 TEXT NOT NULL,
  notices_sha256 TEXT NOT NULL,
  conditions_sha256 TEXT NOT NULL,
  agreement_sha256 TEXT NOT NULL,
  statement TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS recipient_time ON windows_receipts(recipient_hash, accepted_at);
CREATE INDEX IF NOT EXISTS receipt_time ON windows_receipts(accepted_at);
