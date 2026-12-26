ALTER TABLE ai_settings ADD COLUMN agent text NOT NULL DEFAULT 'default',
 DROP CONSTRAINT ai_settings_pkey, ADD PRIMARY KEY(org,agent);
CREATE TABLE agent_versions(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, org uuid NOT NULL REFERENCES organizations,
 agent text NOT NULL, prompt text NOT NULL, enabled boolean NOT NULL,
 editor uuid NOT NULL REFERENCES members, created timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON agent_versions(org,agent,id DESC);
CREATE TABLE resources(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL REFERENCES organizations,
 owner uuid NOT NULL REFERENCES members, title text NOT NULL, lesson uuid REFERENCES lessons,
 shared boolean NOT NULL, readers uuid[] NOT NULL, student_safe boolean NOT NULL,
 created timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON resources(org,owner);
CREATE TABLE passages(
 resource uuid REFERENCES resources ON DELETE CASCADE, position int, body text NOT NULL,
 embedding real[], encoder text, PRIMARY KEY(resource,position));
