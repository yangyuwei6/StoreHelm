-- 旧库原地改名，保留会话数据和已有外键。
DO $$
BEGIN
    IF to_regclass(format('%I.conversations', current_schema())) IS NOT NULL THEN
        ALTER TABLE conversations RENAME TO sessions;
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS sessions (
    session_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    title text,
    updated_at timestamptz
);
