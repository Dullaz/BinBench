CREATE INDEX idx_prefix_btree ON bin_table (bin_prefix);
---
SELECT bin_data
FROM bin_table
WHERE bin_prefix IN ({prefixes})
ORDER BY length(bin_prefix) DESC;
