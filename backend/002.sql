ALTER TABLE members ADD COLUMN approval text NOT NULL DEFAULT 'approved'
 CHECK(approval IN ('pending','approved','rejected'));
CREATE TABLE invites(
 digest text PRIMARY KEY, org uuid NOT NULL REFERENCES organizations,
 room uuid, child uuid REFERENCES members, issuer uuid NOT NULL REFERENCES members,
 expires timestamptz NOT NULL DEFAULT now()+interval '24 hours',
 applicant uuid REFERENCES members, status text NOT NULL DEFAULT 'unused',
 CHECK(num_nonnulls(room,child)=1), FOREIGN KEY(org,room) REFERENCES classes(org,id));
CREATE TABLE books(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL REFERENCES organizations,
 owner uuid NOT NULL REFERENCES members, title text NOT NULL, edition text NOT NULL,
 UNIQUE(org,id), UNIQUE(owner,title,edition));
CREATE TABLE lessons(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), book uuid NOT NULL REFERENCES books,
 position int NOT NULL, unit text NOT NULL, title text NOT NULL, UNIQUE(book,position), UNIQUE(book,id));
CREATE TABLE class_books(
 org uuid NOT NULL, room uuid NOT NULL, book uuid NOT NULL, PRIMARY KEY(room,book),
 FOREIGN KEY(org,room) REFERENCES classes(org,id), FOREIGN KEY(org,book) REFERENCES books(org,id));
CREATE TABLE progress(
 room uuid NOT NULL, book uuid NOT NULL, lesson uuid NOT NULL, teacher uuid NOT NULL REFERENCES members,
 taught date NOT NULL, PRIMARY KEY(room,lesson), FOREIGN KEY(room,book) REFERENCES class_books,
 FOREIGN KEY(book,lesson) REFERENCES lessons(book,id));
CREATE TABLE materials(
 book uuid PRIMARY KEY REFERENCES books, filename text NOT NULL, content bytea NOT NULL,
 CHECK(octet_length(content) BETWEEN 1 AND 16777216));
