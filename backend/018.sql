CREATE TABLE coach_threads (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student uuid NOT NULL REFERENCES members,
    room uuid NOT NULL REFERENCES classes,
    title bytea NOT NULL,
    transcript bytea NOT NULL,
    version integer NOT NULL DEFAULT 1,
    updated timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX coach_threads_owner ON coach_threads(student,room,updated DESC);
CREATE INDEX coach_threads_expiry ON coach_threads(updated);
