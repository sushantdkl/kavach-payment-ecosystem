-- Double-entry ledger. The rules are enforced here as well as in the application, so a fault in
-- the application cannot create or lose money.
CREATE SCHEMA pay;

CREATE TABLE pay.merchants (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id   uuid NOT NULL UNIQUE REFERENCES auth.accounts (id),
    name       text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    category   text NOT NULL CHECK (length(category) BETWEEN 1 AND 40),
    status     text NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'approved', 'declined', 'suspended')),
    created_at timestamptz NOT NULL DEFAULT now(),
    decided_at timestamptz,
    decided_by uuid REFERENCES auth.accounts (id)
);
CREATE INDEX merchants_by_status ON pay.merchants (status, created_at);

-- Amounts are whole paisa. Only the funding account, which issues sandbox money, may be negative.
CREATE TABLE pay.ledger_accounts (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind        text NOT NULL CHECK (kind IN ('wallet', 'merchant', 'funding')),
    account_id  uuid UNIQUE REFERENCES auth.accounts (id),
    merchant_id uuid UNIQUE REFERENCES pay.merchants (id),
    balance     bigint NOT NULL DEFAULT 0,
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT one_owner CHECK (
        (kind = 'wallet') = (account_id IS NOT NULL)
        AND (kind = 'merchant') = (merchant_id IS NOT NULL)),
    CONSTRAINT no_overdraft CHECK (balance >= 0 OR kind = 'funding')
);
CREATE UNIQUE INDEX one_funding_account ON pay.ledger_accounts (kind) WHERE kind = 'funding';
INSERT INTO pay.ledger_accounts (kind) VALUES ('funding');

CREATE TABLE pay.transactions (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind         text NOT NULL CHECK (kind IN ('top_up', 'transfer', 'payment', 'refund')),
    reference_id uuid NOT NULL,
    note         text NOT NULL DEFAULT '' CHECK (length(note) <= 200),
    created_at   timestamptz NOT NULL DEFAULT now(),
    -- One payment can move money once, whatever the application does.
    CONSTRAINT one_transaction_per_event UNIQUE (kind, reference_id)
);

CREATE TABLE pay.entries (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id uuid NOT NULL REFERENCES pay.transactions (id),
    account_id     uuid NOT NULL REFERENCES pay.ledger_accounts (id),
    amount         bigint NOT NULL CHECK (amount <> 0),
    balance_after  bigint NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (transaction_id, account_id)
);
CREATE INDEX entries_by_account ON pay.entries (account_id, id DESC);

-- The only way a balance changes is by adding an entry.
CREATE FUNCTION pay.apply_entry() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pay, pg_temp AS $$
DECLARE changed bigint;
BEGIN
    UPDATE pay.ledger_accounts SET balance = balance + NEW.amount
    WHERE id = NEW.account_id RETURNING balance INTO changed;
    IF changed IS DISTINCT FROM NEW.balance_after THEN
        RAISE EXCEPTION 'entry expects balance % but the account holds %', NEW.balance_after, changed
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER apply_entry BEFORE INSERT ON pay.entries
    FOR EACH ROW EXECUTE FUNCTION pay.apply_entry();

-- Checked when the database transaction commits, once all entries are present.
CREATE FUNCTION pay.check_balanced() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pay, pg_temp AS $$
DECLARE total numeric; lines integer; which uuid;
BEGIN
    which := (to_jsonb(NEW) ->> TG_ARGV[0])::uuid;
    SELECT coalesce(sum(amount), 0), count(*) INTO total, lines
    FROM pay.entries WHERE transaction_id = which;
    IF total <> 0 OR lines < 2 THEN
        RAISE EXCEPTION 'transaction % has % entries adding up to %', which, lines, total
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER entries_balanced AFTER INSERT ON pay.entries
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION pay.check_balanced('transaction_id');
CREATE CONSTRAINT TRIGGER transaction_has_entries AFTER INSERT ON pay.transactions
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION pay.check_balanced('id');

CREATE FUNCTION pay.refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only. Correct a mistake with a new entry.', TG_TABLE_NAME;
END $$;
CREATE TRIGGER entries_are_final BEFORE UPDATE OR DELETE OR TRUNCATE ON pay.entries
    FOR EACH STATEMENT EXECUTE FUNCTION pay.refuse_change();
CREATE TRIGGER transactions_are_final BEFORE UPDATE OR DELETE OR TRUNCATE ON pay.transactions
    FOR EACH STATEMENT EXECUTE FUNCTION pay.refuse_change();

-- Locking needs the UPDATE right, which the application does not have on balances.
-- Always in ID order, so two movements can never wait for each other.
CREATE FUNCTION pay.lock_accounts(ids uuid[])
RETURNS TABLE (id uuid, kind text, balance bigint)
LANGUAGE sql SECURITY DEFINER SET search_path = pay, pg_temp AS $$
    SELECT a.id, a.kind, a.balance FROM pay.ledger_accounts a
    WHERE a.id = ANY (ids) ORDER BY a.id FOR UPDATE
$$;

GRANT USAGE ON SCHEMA pay TO kavach_pay_app;
GRANT SELECT, INSERT ON pay.merchants, pay.transactions, pay.entries TO kavach_pay_app;
GRANT SELECT, INSERT (kind, account_id, merchant_id) ON pay.ledger_accounts TO kavach_pay_app;
GRANT UPDATE (status, decided_at, decided_by) ON pay.merchants TO kavach_pay_app;
REVOKE EXECUTE ON FUNCTION pay.lock_accounts(uuid[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pay.lock_accounts(uuid[]) TO kavach_pay_app;
