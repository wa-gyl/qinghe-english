CREATE TABLE papers(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL,
 room uuid NOT NULL, owner uuid NOT NULL REFERENCES members,
 title text NOT NULL, category text NOT NULL, questions jsonb NOT NULL,
 original text NOT NULL, filename text NOT NULL,
 revision integer NOT NULL DEFAULT 1, published timestamptz,
 opens timestamptz NOT NULL, due timestamptz NOT NULL CHECK(due>opens),
 FOREIGN KEY(org,room) REFERENCES classes(org,id));
CREATE INDEX papers_room ON papers(room,opens);
CREATE TABLE paper_keys(paper uuid PRIMARY KEY REFERENCES papers, answers jsonb NOT NULL);
CREATE TABLE attempts(
 paper uuid REFERENCES papers, student uuid REFERENCES members,
 answers jsonb NOT NULL DEFAULT '{}', revision int NOT NULL DEFAULT 0,
 saved timestamptz, submitted timestamptz, receipt uuid UNIQUE,
 PRIMARY KEY(paper,student));
CREATE INDEX attempts_student ON attempts(student,paper);
