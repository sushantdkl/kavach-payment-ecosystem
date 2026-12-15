-- The application signs in as this role. It owns nothing and cannot rewrite history.
-- The setup step gives it a password; until then it cannot sign in.
DO $$ BEGIN
    CREATE ROLE kavach_pay_app NOLOGIN;
EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
END $$;

CREATE TABLE auth.accounts (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email         text NOT NULL,
    full_name     text NOT NULL CHECK (length(full_name) BETWEEN 1 AND 100),
    password_hash text NOT NULL,
    status        text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen')),
    role          text NOT NULL DEFAULT 'customer'
                  CHECK (role IN ('customer', 'viewer', 'operator', 'finance', 'administrator')),
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT accounts_email_is_lowercase CHECK (email = lower(email)),
    CONSTRAINT accounts_email_key UNIQUE (email)
);

CREATE TABLE auth.sessions (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id    uuid NOT NULL REFERENCES auth.accounts (id),
    user_agent    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_used_at  timestamptz NOT NULL DEFAULT now(),
    expires_at    timestamptz NOT NULL,
    revoked_at    timestamptz,
    revoke_reason text CHECK (revoke_reason IN
                  ('logout', 'logout_everywhere', 'token_reuse', 'password_changed', 'frozen')),
    CONSTRAINT sessions_revocation_has_reason CHECK ((revoked_at IS NULL) = (revoke_reason IS NULL))
);
CREATE INDEX sessions_live_by_account ON auth.sessions (account_id) WHERE revoked_at IS NULL;

-- Only a SHA-256 hash is stored. The token is 256 random bits, so a fast hash is enough.
CREATE TABLE auth.refresh_tokens (
    token_hash bytea PRIMARY KEY CHECK (length(token_hash) = 32),
    session_id uuid NOT NULL REFERENCES auth.sessions (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    used_at    timestamptz
);
CREATE INDEX refresh_tokens_by_session ON auth.refresh_tokens (session_id);
-- At most one unused token per session, whatever the application does.
CREATE UNIQUE INDEX refresh_tokens_one_unused ON auth.refresh_tokens (session_id)
    WHERE used_at IS NULL;

-- Shared by all pods: a limit held in memory would grow with the replica count.
-- UNLOGGED skips the write-ahead log. Losing these counters in a crash is acceptable.
CREATE UNLOGGED TABLE auth.rate_limits (
    bucket     bytea PRIMARY KEY CHECK (length(bucket) = 32),
    attempts   integer NOT NULL CHECK (attempts >= 0),
    expires_at timestamptz NOT NULL
);
CREATE INDEX rate_limits_by_expiry ON auth.rate_limits (expires_at);

GRANT USAGE ON SCHEMA auth TO kavach_pay_app;
GRANT SELECT, INSERT ON auth.accounts TO kavach_pay_app;
GRANT UPDATE (password_hash, status, role) ON auth.accounts TO kavach_pay_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON auth.sessions, auth.refresh_tokens, auth.rate_limits
    TO kavach_pay_app;
