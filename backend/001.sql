CREATE TABLE organizations(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text UNIQUE NOT NULL);
CREATE TABLE users(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), login text UNIQUE NOT NULL, name text NOT NULL, password_hash text NOT NULL);
CREATE TABLE members(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL REFERENCES organizations,
 account uuid NOT NULL REFERENCES users, role text NOT NULL CHECK(role IN ('admin','teacher','student','parent')),
 active boolean NOT NULL DEFAULT true, UNIQUE(org,account,role), UNIQUE(org,id,role));
CREATE TABLE classes(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL REFERENCES organizations,
 name text NOT NULL, UNIQUE(org,name), UNIQUE(org,id));
CREATE TABLE access(
 org uuid NOT NULL, room uuid NOT NULL, member uuid NOT NULL,
 role text NOT NULL CHECK(role IN ('teacher','student')), permissions text[] NOT NULL DEFAULT '{}',
 PRIMARY KEY(room,member), FOREIGN KEY(org,room) REFERENCES classes(org,id),
 FOREIGN KEY(org,member,role) REFERENCES members(org,id,role));
CREATE TABLE guardians(
 org uuid NOT NULL, parent uuid NOT NULL, child uuid NOT NULL,
 p_role text GENERATED ALWAYS AS ('parent') STORED, c_role text GENERATED ALWAYS AS ('student') STORED,
 PRIMARY KEY(parent,child), FOREIGN KEY(org,parent,p_role) REFERENCES members(org,id,role),
 FOREIGN KEY(org,child,c_role) REFERENCES members(org,id,role));
CREATE TABLE sessions(token_hash text PRIMARY KEY, member uuid NOT NULL REFERENCES members, expires timestamptz DEFAULT now()+interval '8 hours');
CREATE TABLE audit(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor uuid REFERENCES members, action text, target text, at timestamptz DEFAULT now());
CREATE TABLE failures(login text PRIMARY KEY, attempts int DEFAULT 1, since timestamptz DEFAULT now());
