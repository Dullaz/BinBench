CREATE INDEX idx_range_spgist ON bin_table USING spgist (bin_range);
---
SELECT bin_data
FROM bin_table
WHERE '{bin_number}'::bigint <@ bin_range;
