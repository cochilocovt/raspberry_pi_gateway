BEGIN;
CREATE SCHEMA IF NOT EXISTS eto;
CREATE TABLE IF NOT EXISTS eto.events (
  id text PRIMARY KEY,
  sha256 text NOT NULL,
  body jsonb NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS eto_stroke_identity ON eto.events
  ((body->>'run_id'), ((body->>'stroke')::int)) WHERE body->>'kind' = 'stroke';
CREATE INDEX IF NOT EXISTS eto_event_command ON eto.events ((body->>'cmd_id'));
CREATE INDEX IF NOT EXISTS eto_event_time ON eto.events ((body->>'ts'), id);

CREATE TABLE IF NOT EXISTS eto.integrity (
  id text NOT NULL,
  sha256 text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (id, sha256)
);
CREATE TABLE IF NOT EXISTS eto.live (
  name text PRIMARY KEY,
  body jsonb NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS eto.commands (
  id uuid PRIMARY KEY,
  actor text NOT NULL,
  body jsonb NOT NULL,
  status text NOT NULL,
  reason text,
  issued_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS eto_command_time ON eto.commands (issued_at DESC);
CREATE TABLE IF NOT EXISTS eto.audit (
  sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  command_id uuid NOT NULL REFERENCES eto.commands (id),
  status text NOT NULL,
  reason text,
  evidence text,
  at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS eto.sessions (
  token text PRIMARY KEY,
  actor text NOT NULL,
  role text NOT NULL CHECK (role IN ('operator','viewer')),
  csrf text NOT NULL,
  expires_at timestamptz NOT NULL
);
GRANT USAGE ON SCHEMA eto TO eto_app;
GRANT SELECT, INSERT ON eto.events, eto.integrity, eto.audit TO eto_app;
GRANT SELECT, INSERT, UPDATE ON eto.live, eto.commands TO eto_app;
GRANT SELECT, INSERT, DELETE ON eto.sessions TO eto_app;
GRANT USAGE ON SEQUENCE eto.audit_sequence_seq TO eto_app;
COMMIT;
