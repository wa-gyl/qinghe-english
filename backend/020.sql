ALTER TABLE resources ADD COLUMN room uuid,
 ADD FOREIGN KEY(org,room) REFERENCES classes(org,id),
 ADD COLUMN preview int NOT NULL DEFAULT 0 CHECK(preview BETWEEN 0 AND 5),
 ADD COLUMN keywords text NOT NULL DEFAULT '';
CREATE INDEX ON resources(org,room) WHERE room IS NOT NULL;
ALTER TABLE passages ADD COLUMN heading text NOT NULL DEFAULT '';
