CREATE TABLE ai_tasks(
 id uuid PRIMARY KEY, org uuid NOT NULL, actor uuid NOT NULL, role text NOT NULL,
 room uuid, kind text NOT NULL, status text NOT NULL, steps jsonb NOT NULL,
 started timestamptz NOT NULL DEFAULT clock_timestamp(),
 updated timestamptz NOT NULL DEFAULT clock_timestamp(), elapsed integer NOT NULL DEFAULT 0
);
CREATE INDEX ai_tasks_history ON ai_tasks(org,started DESC,id DESC);
