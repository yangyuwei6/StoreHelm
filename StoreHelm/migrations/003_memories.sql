ALTER TABLE sessions ADD COLUMN IF NOT EXISTS memory_watermark text;

CREATE TABLE IF NOT EXISTS memories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    content varchar(200) NOT NULL,
    category varchar(20) NOT NULL CHECK (category IN ('profile', 'preference', 'constraint')),
    source_session_id uuid NOT NULL,
    source_message_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
