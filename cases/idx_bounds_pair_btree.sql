CREATE INDEX idx_bounds_pair_btree ON bin_table (bin_lower_bound, bin_upper_bound);
---
SELECT bin_data
FROM bin_table
WHERE '{bin_number}'::bigint BETWEEN bin_lower_bound AND bin_upper_bound;
