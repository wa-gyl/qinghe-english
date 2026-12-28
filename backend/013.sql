CREATE TABLE enabled_specialties(
 org uuid REFERENCES organizations, skill text,
 PRIMARY KEY(org,skill)
);
