CREATE INDEX idx_bin8_btree ON bin_table (bin_8);
---
SELECT bin_data
FROM bin_table
WHERE bin_8 = LEFT('{bin_number}', 8)::int;
