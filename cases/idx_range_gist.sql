CREATE INDEX idx_range_gist ON bin_table USING gist (bin_range);
---
SELECT bin_data
FROM bin_table
WHERE '{bin_number}'::bigint <@ bin_range;
