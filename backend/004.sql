ALTER TABLE papers ADD COLUMN show_keys boolean NOT NULL DEFAULT false;
CREATE TABLE marks(
 paper uuid NOT NULL, student uuid NOT NULL, version integer NOT NULL,
 scores jsonb NOT NULL, total integer NOT NULL, note text NOT NULL,
 teacher uuid NOT NULL REFERENCES members, created timestamptz NOT NULL DEFAULT now(),
 released timestamptz, PRIMARY KEY(paper,student,version),
 FOREIGN KEY(paper,student) REFERENCES attempts);
CREATE TABLE photos(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), paper uuid NOT NULL,
 student uuid NOT NULL, question int NOT NULL, image bytea NOT NULL,
 added timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(paper,student) REFERENCES attempts);
CREATE INDEX photos_by_attempt ON photos(paper,student,question);
