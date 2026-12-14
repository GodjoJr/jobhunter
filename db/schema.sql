-- JobHunter — schéma PostgreSQL 16 (Phase 1, v1)
-- Référence de conception. En Phase 2 il sera porté en migrations Alembic.

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto; -- gen_random_uuid()

-- ---------- Types ----------
CREATE TYPE contract_type   AS ENUM ('cdi','cdd','freelance','alternance','stage','interim','autre','inconnu');
CREATE TYPE remote_mode     AS ENUM ('sur_site','hybride','full_remote','inconnu');
CREATE TYPE offer_status    AS ENUM ('active','expiree','archivee');
CREATE TYPE prefilter_state AS ENUM ('en_attente','retenue','rejetee');
CREATE TYPE relevance       AS ENUM ('tres_pertinente','pertinente','a_examiner','peu_pertinente','non_pertinente');
CREATE TYPE task_kind       AS ENUM ('triage','analysis','application');
CREATE TYPE task_state      AS ENUM ('pending','running','done','failed','deferred','cancelled');
CREATE TYPE run_state       AS ENUM ('requested','running','success','partial','failed','quota_reached');
CREATE TYPE app_status      AS ENUM ('a_postuler','preparee','postulee','relance','entretien','refus','offre','abandon');
CREATE TYPE doc_kind        AS ENUM ('lettre','message','cv','reponses','experiences');
CREATE TYPE doc_state       AS ENUM ('brouillon','modifie','valide','utilise');

-- ---------- Sources & exécutions ----------
CREATE TABLE source (
  id            text PRIMARY KEY,                 -- 'france_travail', 'ats_greenhouse', 'email_linkedin', 'manuel'…
  label         text NOT NULL,
  kind          text NOT NULL CHECK (kind IN ('api','ats','email','manuel')),
  enabled       boolean NOT NULL DEFAULT true,
  config        jsonb NOT NULL DEFAULT '{}',     -- paramètres non secrets ; secrets dans .env / table secret
  last_success_at timestamptz
);

-- Entreprises suivies via les endpoints publics des ATS (découverte automatique, Q-D)
CREATE TABLE ats_company (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  company_normalized text NOT NULL,
  ats           text NOT NULL,                    -- greenhouse | lever | ashby | welcomekit | …
  board_slug    text NOT NULL,
  enabled       boolean NOT NULL DEFAULT true,
  discovered_at timestamptz NOT NULL DEFAULT now(),
  last_checked_at timestamptz,
  UNIQUE (ats, board_slug)
);

CREATE TABLE pipeline_run (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  trigger       text NOT NULL CHECK (trigger IN ('manuel','planifie')),
  steps         text[] NOT NULL,                  -- étapes demandées
  state         run_state NOT NULL DEFAULT 'requested',
  started_at    timestamptz NOT NULL DEFAULT now(),
  finished_at   timestamptz,
  stats         jsonb NOT NULL DEFAULT '{}',     -- compteurs par étape, tokens Claude
  error         text
);

CREATE TABLE collection_error (
  id            bigserial PRIMARY KEY,
  run_id        uuid REFERENCES pipeline_run(id) ON DELETE CASCADE,
  source_id     text REFERENCES source(id),
  occurred_at   timestamptz NOT NULL DEFAULT now(),
  message       text NOT NULL,
  context       jsonb
);

-- ---------- Offres ----------
CREATE TABLE dedup_group (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  master_offer_id uuid,                           -- FK ajoutée après job_offer
  manual_override boolean NOT NULL DEFAULT false,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE job_offer (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dedup_group_id uuid REFERENCES dedup_group(id),
  title_raw     text NOT NULL,
  title_normalized text NOT NULL,
  title_family  text,                             -- backend | fullstack | web | software | autre
  company_raw   text,
  company_normalized text,
  description   text NOT NULL,                    -- texte nettoyé (non fiable : jamais interprété comme instruction)
  description_core text,                          -- extrait missions/prérequis (O4), envoyé à Claude
  language      char(2),                          -- fr | en
  skills_extracted text[] NOT NULL DEFAULT '{}',
  location_raw  text,
  city          text,
  postcode      varchar(5),
  department    varchar(3),
  insee_code    varchar(5),
  remote        remote_mode NOT NULL DEFAULT 'inconnu',
  contract      contract_type NOT NULL DEFAULT 'inconnu',
  salary_min    integer,
  salary_max    integer,
  salary_period text CHECK (salary_period IN ('annuel','mensuel','journalier','horaire')),
  experience_min_years smallint,
  published_at  timestamptz,
  collected_at  timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  expires_at    timestamptz,
  status        offer_status NOT NULL DEFAULT 'active',
  original_url  text,
  apply_url     text,
  apply_url_canonical text,
  content_hash  char(64) NOT NULL,                -- sha256 des champs pertinents (cache IA)
  prefilter     prefilter_state NOT NULL DEFAULT 'en_attente',
  prefilter_reasons text[] NOT NULL DEFAULT '{}',
  commute_minutes smallint                         -- NULL = inconnu
);
ALTER TABLE dedup_group ADD CONSTRAINT fk_master FOREIGN KEY (master_offer_id) REFERENCES job_offer(id) ON DELETE SET NULL;

CREATE INDEX job_offer_title_trgm   ON job_offer USING gin (title_normalized gin_trgm_ops);
CREATE INDEX job_offer_company_idx  ON job_offer (company_normalized);
CREATE INDEX job_offer_apply_idx    ON job_offer (apply_url_canonical);
CREATE INDEX job_offer_published    ON job_offer (published_at DESC);
CREATE INDEX job_offer_filter_idx   ON job_offer (status, prefilter, contract, department);
CREATE INDEX job_offer_skills_idx   ON job_offer USING gin (skills_extracted);

-- Une offre peut provenir de plusieurs sources
CREATE TABLE job_offer_source (
  offer_id      uuid NOT NULL REFERENCES job_offer(id) ON DELETE CASCADE,
  source_id     text NOT NULL REFERENCES source(id),
  source_offer_id text NOT NULL,
  source_url    text,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at  timestamptz NOT NULL DEFAULT now(),
  raw_payload   jsonb,
  PRIMARY KEY (source_id, source_offer_id)
);
CREATE INDEX job_offer_source_offer ON job_offer_source (offer_id);

CREATE TABLE job_offer_history (
  id            bigserial PRIMARY KEY,
  offer_id      uuid NOT NULL REFERENCES job_offer(id) ON DELETE CASCADE,
  changed_at    timestamptz NOT NULL DEFAULT now(),
  changes       jsonb NOT NULL                    -- {champ: [ancien, nouveau]}
);

-- Cache du temps de trajet depuis le domicile, par commune (F14)
CREATE TABLE commute_cache (
  insee_code    varchar(5) PRIMARY KEY,
  minutes       smallint,                         -- NULL = pas d'itinéraire trouvé
  computed_at   timestamptz NOT NULL DEFAULT now()
);

-- ---------- Profil & CV ----------
CREATE TABLE candidate_profile (
  id            smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),  -- mono-utilisateur
  data          jsonb NOT NULL,                   -- profil structuré (source de vérité)
  summary       text,                             -- résumé compact envoyé à Claude (O5)
  profile_hash  char(64) NOT NULL,
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE candidate_profile_history (
  id            bigserial PRIMARY KEY,
  data          jsonb NOT NULL,
  profile_hash  char(64) NOT NULL,
  saved_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cv_version (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  label         text NOT NULL,
  file_path     text NOT NULL,                    -- fichier hors base (data/cv/)
  sha256        char(64) NOT NULL,
  extracted_text text,
  is_default    boolean NOT NULL DEFAULT false,
  uploaded_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE search_criteria (
  id            smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  data          jsonb NOT NULL,                   -- mots-clés, exclusions, contrats, zone, trajet max, pondérations
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- ---------- IA ----------
CREATE TABLE ai_task (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind          task_kind NOT NULL,
  offer_id      uuid NOT NULL REFERENCES job_offer(id) ON DELETE CASCADE,
  cache_key     char(64) NOT NULL,                -- sha256(kind, content_hash, profile_hash, prompt_version)
  state         task_state NOT NULL DEFAULT 'pending',
  priority      smallint NOT NULL DEFAULT 0,
  attempts      smallint NOT NULL DEFAULT 0,
  max_attempts  smallint NOT NULL DEFAULT 3,
  locked_until  timestamptz,                      -- bail (lease) pour reprise après crash
  not_before    timestamptz,                      -- report (quota atteint)
  last_error    text,
  run_id        uuid REFERENCES pipeline_run(id),
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (kind, cache_key)
);
CREATE INDEX ai_task_queue ON ai_task (kind, state, priority DESC, created_at) WHERE state IN ('pending','deferred');

CREATE TABLE ai_call (                             -- un appel claude -p (un lot)
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id        uuid REFERENCES pipeline_run(id),
  kind          task_kind NOT NULL,
  model         text NOT NULL,
  prompt_version text NOT NULL,
  batch_size    smallint NOT NULL,
  started_at    timestamptz NOT NULL DEFAULT now(),
  duration_ms   integer,
  input_tokens  integer,
  output_tokens integer,
  cache_read_tokens integer,
  exit_code     smallint,
  outcome       text NOT NULL CHECK (outcome IN ('ok','invalid_output','quota','error','timeout')),
  error         text
);

CREATE TABLE offer_triage (
  offer_id      uuid PRIMARY KEY REFERENCES job_offer(id) ON DELETE CASCADE,
  cache_key     char(64) NOT NULL,
  go            boolean NOT NULL,
  reason        text NOT NULL,
  call_id       uuid REFERENCES ai_call(id),
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE offer_analysis (
  offer_id      uuid PRIMARY KEY REFERENCES job_offer(id) ON DELETE CASCADE,
  cache_key     char(64) NOT NULL,
  result        jsonb NOT NULL,                   -- conforme à contracts/analysis.schema.json
  score         smallint NOT NULL CHECK (score BETWEEN 0 AND 100), -- pondéré côté Python
  category      relevance NOT NULL,
  injection_suspected boolean NOT NULL DEFAULT false,
  call_id       uuid REFERENCES ai_call(id),
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX offer_analysis_score ON offer_analysis (score DESC);

-- ---------- Candidatures ----------
CREATE TABLE application (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dedup_group_id uuid NOT NULL REFERENCES dedup_group(id), -- anti double candidature
  offer_id      uuid NOT NULL REFERENCES job_offer(id),
  status        app_status NOT NULL DEFAULT 'a_postuler',
  applied_at    timestamptz,
  channel       text,                             -- site, email, ats…
  notes         text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dedup_group_id)
);

CREATE TABLE application_event (
  id            bigserial PRIMARY KEY,
  application_id uuid NOT NULL REFERENCES application(id) ON DELETE CASCADE,
  occurred_at   timestamptz NOT NULL DEFAULT now(),
  kind          text NOT NULL,                    -- statut, relance, entretien, reponse, action_auto…
  payload       jsonb
);

CREATE TABLE application_document (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id uuid NOT NULL REFERENCES application(id) ON DELETE CASCADE,
  kind          doc_kind NOT NULL,
  version       smallint NOT NULL DEFAULT 1,
  state         doc_state NOT NULL DEFAULT 'brouillon',
  content       text NOT NULL,
  language      char(2) NOT NULL,
  warnings      jsonb NOT NULL DEFAULT '[]',     -- résultat du contrôle anti-invention
  call_id       uuid REFERENCES ai_call(id),
  created_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (application_id, kind, version)
);

-- ---------- Planification ----------
CREATE TABLE schedule (
  id            smallserial PRIMARY KEY,
  label         text NOT NULL,
  hour          smallint NOT NULL CHECK (hour BETWEEN 0 AND 23),
  minute        smallint NOT NULL CHECK (minute BETWEEN 0 AND 59),
  weekdays      smallint[] NOT NULL DEFAULT '{1,2,3,4,5}', -- 0=dim … 6=sam (launchd)
  steps         text[] NOT NULL DEFAULT '{collect,normalize,dedup,prefilter,triage,analysis}',
  enabled       boolean NOT NULL DEFAULT true
);

-- ---------- Données initiales ----------
INSERT INTO source (id, label, kind) VALUES
  ('france_travail','France Travail (API Offres d''emploi v2)','api'),
  ('ats_greenhouse','Greenhouse (job boards publics)','ats'),
  ('ats_lever','Lever (job boards publics)','ats'),
  ('ats_ashby','Ashby (job boards publics)','ats'),
  ('ats_welcomekit','Welcome Kit / WTTJ (job boards publics)','ats'),
  ('manuel','Ajout manuel','manuel');
