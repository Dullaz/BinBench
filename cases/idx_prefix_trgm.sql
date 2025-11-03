CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_prefix_trgm ON bin_table USING gin (bin_prefix gin_trgm_ops);
---
SELECT bin_data
FROM bin_table
WHERE bin_prefix LIKE '{bin_number}%'
ORDER BY length(bin_prefix) DESC;
