CREATE TABLE messages(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 room uuid NOT NULL REFERENCES classes,
 sender uuid NOT NULL REFERENCES members,
 student uuid NOT NULL REFERENCES members,
 teacher uuid REFERENCES members,
 starts date, ends date,
 body text NOT NULL,
 created timestamptz NOT NULL DEFAULT now(),
 status text NOT NULL DEFAULT 'pending',
 handler uuid REFERENCES members,
 reply text, handled timestamptz, seen boolean NOT NULL DEFAULT false,
 CHECK ((teacher IS NOT NULL AND sender=student AND starts IS NULL AND ends IS NULL AND status IN ('pending','answered'))
     OR (teacher IS NULL AND starts IS NOT NULL AND ends IS NOT NULL AND starts<=ends AND status IN ('pending','approved','rejected')))
);
CREATE INDEX messages_room ON messages(room,created DESC);
