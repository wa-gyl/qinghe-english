-- Only tests already open at departure can suspend tutoring.
ALTER TABLE attempts ADD COLUMN departed_at timestamptz;
UPDATE attempts a SET departed_at=now() FROM papers p
 WHERE p.id=a.paper AND NOT EXISTS (SELECT 1 FROM access x WHERE x.room=p.room AND x.member=a.student);

CREATE FUNCTION sync_student_papers() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN
   PERFORM 1 FROM classes WHERE id=OLD.room FOR NO KEY UPDATE;
   UPDATE attempts a SET departed_at=clock_timestamp() FROM papers p
     WHERE a.paper=p.id AND p.room=OLD.room AND a.student=OLD.member;
   RETURN OLD;
 END IF;
 -- Serialize with publication in the same classroom.
 PERFORM 1 FROM classes WHERE id=NEW.room FOR NO KEY UPDATE;
 UPDATE attempts a SET departed_at=NULL FROM papers p
   WHERE a.paper=p.id AND p.room=NEW.room AND a.student=NEW.member AND a.departed_at IS NOT NULL;
 INSERT INTO attempts(paper,student)
   SELECT p.id,NEW.member FROM papers p JOIN members m ON m.id=NEW.member
   WHERE p.room=NEW.room AND m.active AND p.published IS NOT NULL AND p.due>clock_timestamp()
   ON CONFLICT DO NOTHING;
 RETURN NEW;
END $$;
CREATE TRIGGER student_entered AFTER INSERT ON access FOR EACH ROW
 WHEN (NEW.role='student') EXECUTE FUNCTION sync_student_papers();
CREATE TRIGGER student_left AFTER DELETE ON access FOR EACH ROW
 WHEN (OLD.role='student') EXECUTE FUNCTION sync_student_papers();

INSERT INTO attempts(paper,student)
 SELECT p.id,x.member FROM papers p JOIN access x ON x.room=p.room
 JOIN members m ON m.id=x.member WHERE x.role='student' AND m.active
 AND p.published IS NOT NULL AND p.due>clock_timestamp() ON CONFLICT DO NOTHING;

-- Legacy counters have no source address. Start a rolling window of failures per source.
TRUNCATE failures;
ALTER TABLE failures DROP CONSTRAINT failures_pkey, DROP COLUMN attempts, ADD COLUMN source text NOT NULL;
CREATE INDEX failure_source ON failures(source,login);
CREATE INDEX failure_expiry ON failures(since);
