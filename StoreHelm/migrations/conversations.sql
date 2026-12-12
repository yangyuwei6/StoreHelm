CREATE TABLE IF NOT EXISTS conversations (
    session_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    title text,
    updated_at timestamptz
);
