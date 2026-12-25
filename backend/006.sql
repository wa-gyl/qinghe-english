CREATE TABLE decks(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 org uuid NOT NULL,room uuid NOT NULL,teacher uuid NOT NULL REFERENCES members,
 filename text NOT NULL,original bytea NOT NULL,source jsonb NOT NULL,
 pages jsonb NOT NULL DEFAULT '[]',revision int NOT NULL DEFAULT 1,
 published boolean NOT NULL DEFAULT false,created timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(org,room) REFERENCES classes(org,id));
CREATE INDEX decks_room ON decks(room,created);
CREATE TABLE reading_positions(
 deck uuid REFERENCES decks,student uuid REFERENCES members,
 revision int NOT NULL,position int NOT NULL,offset_char int NOT NULL,
 PRIMARY KEY(deck,student));
CREATE TABLE voice_settings(
 student uuid PRIMARY KEY REFERENCES members,accent text NOT NULL,voice text NOT NULL,speed real NOT NULL);
