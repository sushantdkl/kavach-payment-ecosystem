-- Four-digit PINs, sign-in on a trusted device, recovery codes, and numbers for receiving money.

-- A number that a person can show to anybody. Unlike an email address it reveals nothing.
-- gen_random_uuid() uses the server's strong random source.
CREATE FUNCTION pay.new_pay_id(prefix text) RETURNS text LANGUAGE sql VOLATILE AS $$
    SELECT prefix || lpad((('x' || substr(replace(gen_random_uuid()::text, '-', ''), 1, 12))::bit(48)
                           ::bigint % 10000000000)::text, 10, '0')
$$;
ALTER TABLE auth.accounts ADD COLUMN pay_id text NOT NULL UNIQUE DEFAULT pay.new_pay_id('KP')
    CHECK (pay_id ~ '^KP[0-9]{10}$');
ALTER TABLE pay.merchants ADD COLUMN pay_id text NOT NULL UNIQUE DEFAULT pay.new_pay_id('KM')
    CHECK (pay_id ~ '^KM[0-9]{10}$');
GRANT EXECUTE ON FUNCTION pay.new_pay_id(text) TO kavach_pay_app;

-- `failures` counts wrong tries in a row. It is kept here and not in the unlogged table of limits,
-- because a crash must not give somebody new guesses.
CREATE TABLE auth.pins (
    account_id   uuid PRIMARY KEY REFERENCES auth.accounts (id),
    pin_hash     text NOT NULL,
    failures     integer NOT NULL DEFAULT 0 CHECK (failures >= 0),
    locked_until timestamptz,
    changed_at   timestamptz NOT NULL DEFAULT now()
);

-- Both hold 120 random bits or more, so a fast hash is enough.
CREATE TABLE auth.recovery_codes (
    account_id uuid PRIMARY KEY REFERENCES auth.accounts (id),
    code_hash  bytea NOT NULL CHECK (length(code_hash) = 32),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE auth.trusted_devices (
    token_hash bytea PRIMARY KEY CHECK (length(token_hash) = 32),
    account_id uuid NOT NULL REFERENCES auth.accounts (id),
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);
CREATE INDEX trusted_devices_by_account ON auth.trusted_devices (account_id);

ALTER TABLE auth.sessions DROP CONSTRAINT sessions_revoke_reason_check;
ALTER TABLE auth.sessions ADD CONSTRAINT sessions_revoke_reason_check CHECK (revoke_reason IN
    ('logout', 'logout_everywhere', 'token_reuse', 'password_changed', 'frozen', 'recovered'));

GRANT SELECT, INSERT, UPDATE, DELETE ON auth.pins, auth.recovery_codes, auth.trusted_devices
    TO kavach_pay_app;
