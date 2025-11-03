CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS bin_table (
    id UUID PRIMARY KEY,
    bin_prefix TEXT NOT NULL,
    bin_8 INT NOT NULL,
    bin_lower_bound BIGINT NOT NULL,
    bin_upper_bound BIGINT NOT NULL,
    bin_range int8range NOT NULL,
    bin_data TEXT NOT NULL
);