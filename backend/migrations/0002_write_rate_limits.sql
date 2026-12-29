CREATE TABLE write_rate_limits (
    client_key TEXT PRIMARY KEY
        CHECK (length(client_key) = 64 AND client_key NOT GLOB '*[^0-9a-f]*'),
    tokens INTEGER NOT NULL CHECK (tokens BETWEEN -1 AND 60),
    updated_at INTEGER NOT NULL
) WITHOUT ROWID;

CREATE INDEX idx_write_rate_limits_updated_at
    ON write_rate_limits(updated_at);
