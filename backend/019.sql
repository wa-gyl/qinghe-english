CREATE TABLE coach_memory (
    org uuid NOT NULL,
    room uuid NOT NULL,
    student uuid NOT NULL,
    revision uuid NOT NULL DEFAULT gen_random_uuid(),
    snapshot bytea NOT NULL,
    updated timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(room,student),
    FOREIGN KEY(org,room) REFERENCES classes(org,id) ON DELETE CASCADE,
    FOREIGN KEY(room,student) REFERENCES access(room,member) ON DELETE CASCADE
);
CREATE INDEX coach_memory_updated ON coach_memory(updated);
