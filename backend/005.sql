CREATE TABLE topics (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org uuid NOT NULL REFERENCES organizations,
    creator uuid NOT NULL REFERENCES members,
    name text NOT NULL,
    skill text NOT NULL CHECK(skill IN ('词汇','语法','听力','口语','阅读','写作')),
    archived boolean NOT NULL DEFAULT false,
    UNIQUE(org,skill,name)
);
CREATE TABLE question_topics (
    paper uuid NOT NULL REFERENCES papers,
    position int NOT NULL CHECK(position>=0),
    topic uuid NOT NULL REFERENCES topics,
    PRIMARY KEY(paper,position,topic)
);
CREATE TABLE study_log (
    room uuid NOT NULL, lesson uuid NOT NULL, student uuid NOT NULL,
    completed timestamptz DEFAULT now(),
    PRIMARY KEY(room,lesson,student),
    FOREIGN KEY(room,lesson) REFERENCES progress(room,lesson),
    FOREIGN KEY(room,student) REFERENCES access(room,member) ON DELETE CASCADE
);
CREATE TABLE corrections (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    paper uuid NOT NULL, student uuid NOT NULL, position int NOT NULL,
    content text NOT NULL, created timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(paper,student) REFERENCES attempts
);
CREATE INDEX correction_history ON corrections(student,paper,position,created);
