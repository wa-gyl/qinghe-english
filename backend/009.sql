ALTER TABLE study_log DROP CONSTRAINT study_log_room_student_fkey,
 ADD FOREIGN KEY(student) REFERENCES members(id);
ALTER TABLE users ADD COLUMN reset_until timestamptz;
