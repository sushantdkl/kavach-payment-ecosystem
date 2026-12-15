CREATE TABLE pay.payments (
    id           uuid PRIMARY KEY,
    reference    text NOT NULL UNIQUE,
    merchant_id  uuid NOT NULL REFERENCES pay.merchants (id),
    amount       bigint NOT NULL CHECK (amount > 0),
    refunded     bigint NOT NULL DEFAULT 0,
    description  text NOT NULL CHECK (length(description) <= 140),
    order_ref    text NOT NULL DEFAULT '' CHECK (length(order_ref) <= 64),
    state        text NOT NULL DEFAULT 'created'
                 CHECK (state IN ('created', 'completed', 'cancelled')),
    payer_id     uuid REFERENCES auth.accounts (id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    completed_at timestamptz,
    CONSTRAINT refund_within_payment CHECK (refunded BETWEEN 0 AND amount),
    CONSTRAINT completed_has_payer CHECK
        ((state = 'completed') = (payer_id IS NOT NULL AND completed_at IS NOT NULL))
);
CREATE INDEX payments_by_merchant ON pay.payments (merchant_id, created_at DESC);
CREATE INDEX payments_by_time ON pay.payments (created_at DESC);
CREATE INDEX payments_by_payer ON pay.payments (payer_id) WHERE payer_id IS NOT NULL;

-- A completed payment never goes back, and a cancelled one is never paid.
CREATE FUNCTION pay.check_payment_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.state <> OLD.state AND OLD.state <> 'created' THEN
        RAISE EXCEPTION 'payment % cannot go from % to %', OLD.reference, OLD.state, NEW.state
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.refunded < OLD.refunded OR (NEW.refunded > 0 AND NEW.state <> 'completed') THEN
        RAISE EXCEPTION 'payment % has an impossible refund', OLD.reference
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_payment_change BEFORE UPDATE ON pay.payments
    FOR EACH ROW EXECUTE FUNCTION pay.check_payment_change();

CREATE TABLE pay.refunds (
    id         uuid PRIMARY KEY,
    payment_id uuid NOT NULL REFERENCES pay.payments (id),
    amount     bigint NOT NULL CHECK (amount > 0),
    reason     text NOT NULL DEFAULT '' CHECK (length(reason) <= 140),
    created_by uuid REFERENCES auth.accounts (id),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX refunds_by_payment ON pay.refunds (payment_id);

CREATE TABLE pay.transfers (
    id          uuid PRIMARY KEY,
    sender_id   uuid NOT NULL REFERENCES auth.accounts (id),
    receiver_id uuid NOT NULL REFERENCES auth.accounts (id),
    amount      bigint NOT NULL CHECK (amount > 0),
    note        text NOT NULL DEFAULT '' CHECK (length(note) <= 140),
    created_at  timestamptz NOT NULL DEFAULT now(),
    CHECK (sender_id <> receiver_id)
);

-- The same key always gives the same reply, so a retry never pays twice.
CREATE TABLE pay.idempotency_keys (
    owner_id    uuid NOT NULL,
    key         text NOT NULL CHECK (length(key) BETWEEN 8 AND 100),
    fingerprint bytea NOT NULL,
    reply       jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, key)
);
CREATE INDEX idempotency_by_age ON pay.idempotency_keys (created_at);

CREATE TABLE pay.api_keys (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    merchant_id  uuid NOT NULL REFERENCES pay.merchants (id),
    name         text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
    start        text NOT NULL,
    key_hash     bytea NOT NULL UNIQUE CHECK (length(key_hash) = 32),
    created_at   timestamptz NOT NULL DEFAULT now(),
    revoked_at   timestamptz
);
CREATE INDEX api_keys_by_merchant ON pay.api_keys (merchant_id);

CREATE TABLE pay.webhooks (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    merchant_id uuid NOT NULL REFERENCES pay.merchants (id),
    url         text NOT NULL CHECK (length(url) <= 300),
    created_at  timestamptz NOT NULL DEFAULT now(),
    removed_at  timestamptz
);
CREATE INDEX webhooks_by_merchant ON pay.webhooks (merchant_id) WHERE removed_at IS NULL;

-- Transactional outbox: written with the event, sent afterwards by a separate process.
CREATE TABLE pay.webhook_deliveries (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    webhook_id  uuid NOT NULL REFERENCES pay.webhooks (id),
    topic       text NOT NULL,
    payload     jsonb NOT NULL,
    state       text NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'delivered', 'failed')),
    attempts    integer NOT NULL DEFAULT 0,
    next_at     timestamptz NOT NULL DEFAULT now(),
    last_result text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
CREATE INDEX deliveries_waiting ON pay.webhook_deliveries (next_at) WHERE state = 'waiting';
CREATE INDEX deliveries_by_webhook ON pay.webhook_deliveries (webhook_id, created_at DESC);

CREATE TABLE pay.audit_log (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id   uuid REFERENCES auth.accounts (id),
    action     text NOT NULL,
    target     text NOT NULL,
    detail     jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER audit_is_final BEFORE UPDATE OR DELETE OR TRUNCATE ON pay.audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION pay.refuse_change();

CREATE TABLE pay.reconciliations (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_by     uuid REFERENCES auth.accounts (id),
    findings   jsonb NOT NULL,
    checked    jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT ON pay.payments, pay.refunds, pay.transfers, pay.idempotency_keys,
    pay.api_keys, pay.webhooks, pay.webhook_deliveries, pay.audit_log, pay.reconciliations
    TO kavach_pay_app;
GRANT UPDATE (state, payer_id, completed_at, refunded) ON pay.payments TO kavach_pay_app;
GRANT UPDATE (reply), DELETE ON pay.idempotency_keys TO kavach_pay_app;
GRANT UPDATE (revoked_at) ON pay.api_keys TO kavach_pay_app;
GRANT UPDATE (removed_at) ON pay.webhooks TO kavach_pay_app;
GRANT UPDATE (state, attempts, next_at, last_result, finished_at)
    ON pay.webhook_deliveries TO kavach_pay_app;
