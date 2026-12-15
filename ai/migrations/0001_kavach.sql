-- Everything Kavach knows. Nothing here identifies a customer.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kavach_ai_app') THEN
        CREATE ROLE kavach_ai_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
END $$;

CREATE SCHEMA kavach;

CREATE TABLE kavach.services (
    name          text PRIMARY KEY,
    mode          text NOT NULL DEFAULT 'shadow' CHECK (mode IN ('off', 'shadow', 'active')),
    headroom      double precision CHECK (headroom BETWEEN 0 AND 0.5),  -- null: adaptive
    anomaly_guard boolean NOT NULL DEFAULT true,
    smallest      int NOT NULL DEFAULT 1 CHECK (smallest >= 1),
    largest       int NOT NULL DEFAULT 8 CHECK (largest BETWEEN smallest AND 50),
    manual        int CHECK (manual BETWEEN 1 AND 50),
    manual_until  timestamptz,
    objective_ms  double precision NOT NULL DEFAULT 250 CHECK (objective_ms > 0),
    CHECK ((manual IS NULL) = (manual_until IS NULL))
);

-- One controlled workload. Its manifest is written before it starts.
CREATE TABLE kavach.runs (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    purpose     text NOT NULL CHECK (purpose IN ('capacity', 'collection', 'comparison')),
    family      text NOT NULL,
    strategy    text NOT NULL,
    plan        jsonb NOT NULL,
    started_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    valid       boolean,
    reason      text,
    result      jsonb
);

CREATE TABLE kavach.windows (
    service     text NOT NULL REFERENCES kavach.services,
    ended_at    timestamptz NOT NULL,
    seconds     double precision NOT NULL CHECK (seconds > 0),
    arrivals    int NOT NULL CHECK (arrivals >= 0),
    completed   int NOT NULL CHECK (completed >= 0),
    refused     int NOT NULL,
    failed      int NOT NULL,
    load        double precision NOT NULL,
    latency     jsonb,
    endpoints   jsonb NOT NULL,
    ready       int NOT NULL,
    starting    int NOT NULL,
    wanted      int NOT NULL,
    cpu         double precision,
    throttled   double precision,
    memory      double precision,
    db_wait_ms  double precision,
    lost        int NOT NULL,
    unread      int NOT NULL,
    shape       text,
    anomaly     double precision,
    unusual     boolean NOT NULL DEFAULT false,
    run_id      bigint REFERENCES kavach.runs,
    PRIMARY KEY (service, ended_at),
    CHECK (refused + failed <= completed)
);
CREATE INDEX windows_run ON kavach.windows (run_id) WHERE run_id IS NOT NULL;

CREATE TABLE kavach.weights (
    service     text NOT NULL REFERENCES kavach.services,
    endpoint    text NOT NULL,
    cpu_ms      double precision NOT NULL CHECK (cpu_ms > 0),
    weight      double precision NOT NULL CHECK (weight > 0),
    measured_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (service, endpoint)
);

CREATE TABLE kavach.capacities (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service     text NOT NULL REFERENCES kavach.services,
    per_pod     double precision NOT NULL CHECK (per_pod > 0),
    cpu_limit   double precision NOT NULL CHECK (cpu_limit > 0),
    objective_ms double precision NOT NULL,
    detail      jsonb NOT NULL,
    measured_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE kavach.models (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service     text NOT NULL REFERENCES kavach.services,
    kind        text NOT NULL CHECK (kind IN ('forecast', 'anomaly')),
    algorithm   text NOT NULL,
    schema_version int NOT NULL,
    horizon     int NOT NULL,
    state       text NOT NULL CHECK (state IN ('rejected', 'shadow', 'champion', 'retired', 'rolled_back')),
    trained_from timestamptz NOT NULL,
    trained_to  timestamptz NOT NULL,
    windows     int NOT NULL,
    metrics     jsonb NOT NULL,
    settings    jsonb NOT NULL,
    file        bytea NOT NULL,
    sha256      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    changed_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_champion ON kavach.models (service, kind) WHERE state = 'champion';

CREATE TABLE kavach.trainings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service     text NOT NULL REFERENCES kavach.services,
    trigger     text NOT NULL,
    asked_by    text,
    asked_at    timestamptz NOT NULL DEFAULT now(),
    started_at  timestamptz,
    finished_at timestamptz,
    outcome     text,
    detail      jsonb
);
CREATE UNIQUE INDEX one_open_training ON kavach.trainings (service) WHERE finished_at IS NULL;

CREATE TABLE kavach.forecasts (
    service     text NOT NULL REFERENCES kavach.services,
    made_at     timestamptz NOT NULL,
    due_at      timestamptz NOT NULL,
    model_id    bigint NOT NULL REFERENCES kavach.models,
    demand      double precision NOT NULL,  -- when it was made, which is also the simplest forecast
    predicted   double precision NOT NULL,
    actual      double precision,
    PRIMARY KEY (service, made_at, model_id)
);

CREATE TABLE kavach.decisions (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service     text NOT NULL REFERENCES kavach.services,
    at          timestamptz NOT NULL,
    mode        text NOT NULL,
    action      text NOT NULL,
    wanted      int NOT NULL,
    replicas    int NOT NULL,
    need        int NOT NULL,
    demand      double precision NOT NULL,
    forecast    double precision,
    headroom    double precision NOT NULL,
    capacity    double precision NOT NULL,
    model_id    bigint REFERENCES kavach.models,
    reasons     text[] NOT NULL,
    inputs      jsonb NOT NULL,
    result      text NOT NULL CHECK (result IN ('not_needed', 'not_applied', 'applied', 'failed'))
);
CREATE INDEX decisions_recent ON kavach.decisions (service, at DESC);

-- What really happened after Kavach, or anyone else, changed the number of pods.
CREATE TABLE kavach.scalings (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service      text NOT NULL REFERENCES kavach.services,
    decision_id  bigint REFERENCES kavach.decisions,
    seen_at      timestamptz NOT NULL,
    before       int NOT NULL,
    after        int NOT NULL,
    settled_at   timestamptz,
    outcome      text CHECK (outcome IN ('settled', 'timed_out', 'superseded')),
    pods         jsonb
);

-- Who changed what. Staff are known here only by their account id.
CREATE TABLE kavach.events (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at      timestamptz NOT NULL DEFAULT now(),
    actor   text NOT NULL,
    action  text NOT NULL,
    service text,
    detail  jsonb NOT NULL DEFAULT '{}'
);

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA kavach TO kavach_ai_app;
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA kavach TO kavach_ai_app;
GRANT UPDATE ON kavach.services, kavach.runs, kavach.weights, kavach.trainings, kavach.forecasts,
    kavach.scalings TO kavach_ai_app;
GRANT UPDATE (state, changed_at) ON kavach.models TO kavach_ai_app;
