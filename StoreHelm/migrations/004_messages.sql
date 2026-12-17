-- 旧进度是 LangGraph 消息 ID，回填历史时再映射成消息表序号。
DO $$
BEGIN
    IF EXISTS (SELECT FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'sessions'
                 AND column_name = 'memory_watermark' AND data_type = 'text') THEN
        ALTER TABLE sessions RENAME COLUMN memory_watermark TO legacy_memory_watermark;
        ALTER TABLE sessions ADD COLUMN memory_watermark bigint;
        -- NULL 标识尚未回填的旧会话，新会话从 0 开始。
        ALTER TABLE sessions ALTER COLUMN memory_watermark SET DEFAULT 0;
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id uuid NOT NULL,
    role text NOT NULL CHECK (role IN ('user', 'assistant', 'commentary', 'ui')),
    content text,
    view jsonb,
    received_at timestamptz,
    CHECK ((role = 'ui' AND view IS NOT NULL AND content IS NULL)
        OR (role <> 'ui' AND content IS NOT NULL AND view IS NULL))
);

CREATE INDEX IF NOT EXISTS messages_session_idx ON messages(session_id, id);
