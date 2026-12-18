-- Learning schema for PRACTICE.md: users, accounts, transfers,
-- double-entry ledger, idempotency, outbox, and a job queue.
-- This is a simplified mini-ledger, not a copy of the chapter 04 schema:
-- numeric(20,2) instead of minor units, ledger_entries directly on transfers,
-- without ledger_transactions. Field mapping and migration rules:
-- reference/research/postgresql/02-schema-design.md#alignment-with-the-canonical-schema-of-chapter-04
-- The PRACTICE.md tasks rely on this schema; theoretical examples
-- in files 01–02 may use illustrative posts/articles.

CREATE TABLE users (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email       text NOT NULL,
    display_name text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT users_email_unique UNIQUE (email)
);

CREATE TABLE accounts (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    currency    text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    balance     numeric(20, 2) NOT NULL DEFAULT 0 CHECK (balance >= 0),
    version     bigint NOT NULL DEFAULT 0,
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT accounts_user_currency_unique UNIQUE (user_id, currency)
);

CREATE TABLE transfers (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    from_account_id  bigint NOT NULL REFERENCES accounts (id) ON DELETE RESTRICT,
    to_account_id    bigint NOT NULL REFERENCES accounts (id) ON DELETE RESTRICT,
    amount           numeric(20, 2) NOT NULL CHECK (amount > 0),
    status           text NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'completed', 'failed')),
    idempotency_key  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT transfers_different_accounts CHECK (from_account_id <> to_account_id),
    CONSTRAINT transfers_idempotency_key_unique UNIQUE (idempotency_key)
);

CREATE TABLE ledger_entries (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transfer_id uuid NOT NULL REFERENCES transfers (id) ON DELETE CASCADE,
    account_id  bigint NOT NULL REFERENCES accounts (id) ON DELETE RESTRICT,
    -- Signed amount: debit is negative, credit is positive.
    amount      numeric(20, 2) NOT NULL CHECK (amount <> 0),
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ledger_entries_transfer_account_unique UNIQUE (transfer_id, account_id)
);

CREATE TABLE idempotency_keys (
    key             text PRIMARY KEY,
    user_id         uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    request_hash    text NOT NULL,
    status          text NOT NULL DEFAULT 'in_progress'
                    CHECK (status IN ('in_progress', 'completed', 'failed')),
    response_code   integer,
    response_body   jsonb,
    response_headers jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL DEFAULT now() + interval '24 hours',
    CONSTRAINT idempotency_keys_completed_has_response
        CHECK (status <> 'completed' OR response_code IS NOT NULL)
);

CREATE TABLE outbox (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type  text NOT NULL,
    aggregate_id    uuid NOT NULL,
    event_type      text NOT NULL,
    payload         jsonb NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    published_at    timestamptz,
    attempts        integer NOT NULL DEFAULT 0
);

CREATE TABLE jobs (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind        text NOT NULL,
    payload     jsonb NOT NULL DEFAULT '{}'::jsonb,
    status      text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'done', 'failed')),
    run_at      timestamptz NOT NULL DEFAULT now(),
    locked_at   timestamptz,
    locked_by   text,
    attempts    integer NOT NULL DEFAULT 0,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Indexes needed by the exercises.
CREATE INDEX transfers_from_created_idx
    ON transfers (from_account_id, created_at DESC, id DESC);
CREATE INDEX transfers_to_created_idx
    ON transfers (to_account_id, created_at DESC, id DESC);
CREATE INDEX ledger_entries_account_created_idx
    ON ledger_entries (account_id, created_at, id);
CREATE INDEX outbox_unpublished_idx
    ON outbox (created_at, id) WHERE published_at IS NULL;
CREATE INDEX jobs_ready_idx
    ON jobs (run_at, id) WHERE status = 'queued';
CREATE INDEX idempotency_keys_expires_idx
    ON idempotency_keys (expires_at);

-- A small seed dataset so queries return results.
INSERT INTO users (id, email, display_name) VALUES
    ('11111111-1111-4111-8111-111111111111', 'alice@example.com', 'Alice'),
    ('22222222-2222-4222-8222-222222222222', 'bob@example.com',   'Bob'),
    ('33333333-3333-4333-8333-333333333333', 'carol@example.com', 'Carol');

INSERT INTO accounts (user_id, currency, balance) VALUES
    ('11111111-1111-4111-8111-111111111111', 'EUR', 900.00),
    ('22222222-2222-4222-8222-222222222222', 'EUR', 550.00),
    ('33333333-3333-4333-8333-333333333333', 'EUR', 50.00);

INSERT INTO transfers (from_account_id, to_account_id, amount, status, idempotency_key)
VALUES (1, 2, 100.00, 'completed', 'seed-transfer-1'),
       (2, 3, 50.00,  'completed', 'seed-transfer-2');

INSERT INTO ledger_entries (transfer_id, account_id, amount)
SELECT id, from_account_id, -amount FROM transfers WHERE idempotency_key = 'seed-transfer-1'
UNION ALL
SELECT id, to_account_id, amount FROM transfers WHERE idempotency_key = 'seed-transfer-1'
UNION ALL
SELECT id, from_account_id, -amount FROM transfers WHERE idempotency_key = 'seed-transfer-2'
UNION ALL
SELECT id, to_account_id, amount FROM transfers WHERE idempotency_key = 'seed-transfer-2';

INSERT INTO outbox (aggregate_type, aggregate_id, event_type, payload)
SELECT 'transfer', id, 'transfer.completed',
       jsonb_build_object('transfer_id', id, 'amount', amount, 'currency', 'EUR')
FROM transfers;
