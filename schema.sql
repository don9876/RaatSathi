-- RaatSaathi simulation. Re-enable foreign_keys on every new connection.
-- Use UTC timestamps in YYYY-MM-DDTHH:MM:SSZ format throughout.
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 3000;

CREATE TABLE IF NOT EXISTS shelters (
  id TEXT PRIMARY KEY NOT NULL,
  label TEXT NOT NULL,
  family_ok INTEGER NOT NULL CHECK (family_ok IN (0,1)),
  individual_ok INTEGER NOT NULL CHECK (individual_ok IN (0,1)),
  step_free INTEGER NOT NULL CHECK (step_free IN (0,1)),
  available INTEGER NOT NULL CHECK (typeof(available)='integer' AND available >= 0),
  skk_km REAL NOT NULL CHECK (skk_km >= 0),
  av_km REAL NOT NULL CHECK (av_km >= 0)
);

CREATE TABLE IF NOT EXISTS requests (
  id TEXT PRIMARY KEY NOT NULL,
  key_hash TEXT NOT NULL UNIQUE,
  area TEXT NOT NULL CHECK (area IN ('SKK','AV')),
  people INTEGER NOT NULL CHECK (typeof(people)='integer' AND people BETWEEN 1 AND 8),
  group_type TEXT NOT NULL CHECK (group_type IN ('family','individual')),
  step_free INTEGER NOT NULL CHECK (step_free IN (0,1)),
  consent_at TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('waiting','confirmed','exhausted','cancelled')),
  created_at TEXT NOT NULL,
  CHECK (group_type <> 'individual' OR people=1)
);

CREATE TABLE IF NOT EXISTS offers (
  id TEXT PRIMARY KEY NOT NULL,
  request_id TEXT NOT NULL REFERENCES requests(id),
  shelter_id TEXT NOT NULL REFERENCES shelters(id),
  state TEXT NOT NULL CHECK (state IN
    ('pending','accepted','declined','expired','unavailable','cancelled')),
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  decided_at TEXT,
  UNIQUE (request_id, shelter_id),
  CHECK (expires_at > created_at),
  CHECK ((state='pending') = (decided_at IS NULL))
);

CREATE UNIQUE INDEX IF NOT EXISTS offers_one_destination
  ON offers(request_id) WHERE state IN ('pending','accepted');
CREATE INDEX IF NOT EXISTS offers_due ON offers(state,expires_at);
CREATE INDEX IF NOT EXISTS offers_by_desk ON offers(shelter_id,state,expires_at);
