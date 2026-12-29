CREATE TABLE practice_runs(
 id uuid PRIMARY KEY,
 room uuid NOT NULL REFERENCES classes,
 student uuid NOT NULL REFERENCES members,
 topic uuid NOT NULL REFERENCES topics,
 focus text NOT NULL,
 items jsonb NOT NULL,
 scores boolean[],
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 finished timestamptz
);
CREATE INDEX practice_history ON practice_runs(room,student,topic,finished DESC);
