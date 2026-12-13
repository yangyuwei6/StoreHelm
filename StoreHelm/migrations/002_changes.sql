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
    session_id uuid NOT NULL,
    kind text NOT NULL,
    target_id text NOT NULL,
    target_name text NOT NULL,
    before_values jsonb NOT NULL,
    after_values jsonb NOT NULL,
    expected_version bigint,
    note text,
    status text NOT NULL DEFAULT 'pending',
    result text,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- 兼容尚未重建的旧库。
ALTER TABLE changes
    DROP CONSTRAINT IF EXISTS changes_session_id_fkey,
    DROP CONSTRAINT IF EXISTS product_changes_session_id_fkey,
    ADD COLUMN IF NOT EXISTS expected_version bigint,
    ADD COLUMN IF NOT EXISTS note text;
CREATE INDEX IF NOT EXISTS changes_session_idx ON changes(session_id, created_at);

-- 每次启动都会执行此脚本。新约束存在时跳过旧状态迁移。
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'changes'::regclass AND conname = 'changes_status_v2_check'
    ) THEN
        ALTER TABLE changes
            DROP CONSTRAINT IF EXISTS changes_status_check,
            DROP CONSTRAINT IF EXISTS product_changes_status_check;

        UPDATE changes
        SET status = CASE WHEN status = 'conflict' THEN 'failed' ELSE 'discarded' END,
            result = CASE status
                WHEN 'rejected' THEN concat_ws(' ', '用户已拒绝该提案。', result)
                WHEN 'superseded' THEN concat_ws(' ', '该提案已被新提案替换。', result)
                ELSE COALESCE(NULLIF(result, ''), '数据冲突，请重新查询后再提议。')
            END
        WHERE status IN ('rejected', 'superseded', 'conflict');

        ALTER TABLE changes ADD CONSTRAINT changes_status_v2_check CHECK (
            status IN ('pending','applying','applied','discarded','failed','unknown')
        );
    END IF;
END;
$$;
