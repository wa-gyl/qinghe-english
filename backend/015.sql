CREATE TABLE speech_settings(
 org uuid PRIMARY KEY REFERENCES organizations,
 region text NOT NULL, secret bytea NOT NULL, enabled boolean NOT NULL DEFAULT false
);
