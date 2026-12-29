CREATE TABLE tailored_sets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 paper uuid NOT NULL, student uuid NOT NULL, version integer NOT NULL,
 FOREIGN KEY(paper,student,version) REFERENCES marks,
 UNIQUE(paper,student,version),
 topic uuid NOT NULL REFERENCES topics,
 items jsonb NOT NULL,
 reviewer uuid REFERENCES members,
 run uuid UNIQUE REFERENCES practice_runs
);
