CREATE TABLE teaching_skills(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 org uuid NOT NULL REFERENCES organizations,
 name text NOT NULL, instructions text NOT NULL,
 agents text[] NOT NULL CHECK(cardinality(agents)>0),
 enabled boolean NOT NULL DEFAULT true,
 UNIQUE(org,name)
);
CREATE TABLE disabled_skills(
 org uuid REFERENCES organizations, skill text,
 PRIMARY KEY(org,skill)
);
