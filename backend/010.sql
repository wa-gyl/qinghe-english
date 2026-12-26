CREATE TABLE ai_settings(
 org uuid PRIMARY KEY REFERENCES organizations,
 endpoint text NOT NULL, model text NOT NULL, vision text NOT NULL,
 secret bytea NOT NULL, enabled boolean NOT NULL, tutor boolean NOT NULL
);
