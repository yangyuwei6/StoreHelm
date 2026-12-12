-- Upgrade existing proposal cards in place, preserving their identities and decisions.
DO $$
BEGIN
    IF to_regclass(format('%I.product_changes', current_schema())) IS NOT NULL THEN
        ALTER TABLE product_changes RENAME TO changes;
        ALTER TABLE changes RENAME COLUMN product_id TO target_id;
        ALTER TABLE changes ALTER COLUMN target_id TYPE text USING target_id::text;
        ALTER TABLE changes RENAME COLUMN product_name TO target_name;
        ALTER TABLE changes ADD COLUMN kind text NOT NULL DEFAULT 'product_content_update';
        ALTER TABLE changes ALTER COLUMN kind DROP DEFAULT;
        ALTER INDEX IF EXISTS product_changes_session_idx RENAME TO changes_session_idx;
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS changes (
    change_id uuid PRIMARY KEY,
    session_id uuid NOT NULL REFERENCES conversations(session_id),
    kind text NOT NULL,
    target_id text NOT NULL,
    target_name text NOT NULL,
    before_values jsonb NOT NULL,
    after_values jsonb NOT NULL,
    expected_version bigint,
    note text,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN (
        'pending','applying','applied','rejected','superseded','conflict','failed','unknown'
    )),
    result text,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- 兼容尚未重建的旧库。
ALTER TABLE changes
    ADD COLUMN IF NOT EXISTS expected_version bigint,
    ADD COLUMN IF NOT EXISTS note text;
CREATE INDEX IF NOT EXISTS changes_session_idx ON changes(session_id, created_at);
