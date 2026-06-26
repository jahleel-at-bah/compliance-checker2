# 2024 Form 1040 Rule Graph

Generated from `sample_1040_2024_relationship_graph.json`.

## Mermaid (rule dependency graph)
```mermaid
flowchart LR
    1040_10_matches_schedule1_26["1040_10_matches_schedule1_26\\nEQUALS (cross_form)"]
    1040_11_difference["1040_11_difference\\nDIFFERENCE"]
    1040_13_from_8995_or_8995a["1040_13_from_8995_or_8995a\\nANY_OF (cross_form)"]
    1040_14_sum_subfields["1040_14_sum_subfields\\nSUM"]
    1040_15_difference["1040_15_difference\\nMAX"]
    1040_17_matches_schedule2_3["1040_17_matches_schedule2_3\\nEQUALS (cross_form)"]
    1040_18_sum["1040_18_sum\\nSUM"]
    1040_19_from_schedule8812["1040_19_from_schedule8812\\nEQUALS (cross_form)"]
    1040_1a_sum_w2_box1["1040_1a_sum_w2_box1\\nSUM (cross_form)"]
    1040_1e_matches_2441_26["1040_1e_matches_2441_26\\nEQUALS (cross_form)"]
    1040_1f_matches_8839_29["1040_1f_matches_8839_29\\nEQUALS (cross_form)"]
    1040_1g_matches_8919_6["1040_1g_matches_8919_6\\nEQUALS (cross_form)"]
    1040_1z_sum["1040_1z_sum\\nSUM"]
    1040_20_matches_schedule3_8["1040_20_matches_schedule3_8\\nEQUALS (cross_form)"]
    1040_21_sum["1040_21_sum\\nSUM"]
    1040_22_difference["1040_22_difference\\nMAX"]
    1040_23_matches_schedule2_21["1040_23_matches_schedule2_21\\nEQUALS (cross_form)"]
    1040_24_sum["1040_24_sum\\nSUM"]
    1040_25a_sum_w2_withholding["1040_25a_sum_w2_withholding\\nSUM (cross_form)"]
    1040_25b_sum_1099_withholding["1040_25b_sum_1099_withholding\\nSUM (cross_form)"]
    1040_25d_sum["1040_25d_sum\\nSUM"]
    1040_28_from_schedule8812["1040_28_from_schedule8812\\nEQUALS (cross_form)"]
    1040_29_matches_8863_8["1040_29_matches_8863_8\\nEQUALS (cross_form)"]
    1040_31_matches_schedule3_15["1040_31_matches_schedule3_15\\nEQUALS (cross_form)"]
    1040_32_sum["1040_32_sum\\nSUM"]
    1040_33_sum["1040_33_sum\\nSUM"]
    1040_34_difference["1040_34_difference\\nDIFFERENCE"]
    1040_37_difference["1040_37_difference\\nDIFFERENCE"]
    1040_8_matches_schedule1_10["1040_8_matches_schedule1_10\\nEQUALS (cross_form)"]
    1040_9_sum["1040_9_sum\\nSUM"]
    1040_9_sum --> 1040_11_difference
    1040_10_matches_schedule1_26 --> 1040_11_difference
    1040_11_difference --> 1040_15_difference
    1040_14_sum_subfields --> 1040_15_difference
    1040_17_matches_schedule2_3 --> 1040_18_sum
    1040_1a_sum_w2_box1 --> 1040_1z_sum
    1040_1e_matches_2441_26 --> 1040_1z_sum
    1040_1f_matches_8839_29 --> 1040_1z_sum
    1040_1g_matches_8919_6 --> 1040_1z_sum
    1040_19_from_schedule8812 --> 1040_21_sum
    1040_20_matches_schedule3_8 --> 1040_21_sum
    1040_18_sum --> 1040_22_difference
    1040_21_sum --> 1040_22_difference
    1040_22_difference --> 1040_24_sum
    1040_23_matches_schedule2_21 --> 1040_24_sum
    1040_25a_sum_w2_withholding --> 1040_25d_sum
    1040_25b_sum_1099_withholding --> 1040_25d_sum
    1040_28_from_schedule8812 --> 1040_32_sum
    1040_29_matches_8863_8 --> 1040_32_sum
    1040_31_matches_schedule3_15 --> 1040_32_sum
    1040_25d_sum --> 1040_33_sum
    1040_32_sum --> 1040_33_sum
    1040_33_sum --> 1040_34_difference
    1040_24_sum --> 1040_34_difference
    1040_24_sum --> 1040_37_difference
    1040_33_sum --> 1040_37_difference
    1040_1z_sum --> 1040_9_sum
    1040_8_matches_schedule1_10 --> 1040_9_sum
```

## Edge List
1. `1040_9_sum` -> `1040_11_difference`
2. `1040_10_matches_schedule1_26` -> `1040_11_difference`
3. `1040_11_difference` -> `1040_15_difference`
4. `1040_14_sum_subfields` -> `1040_15_difference`
5. `1040_17_matches_schedule2_3` -> `1040_18_sum`
6. `1040_1a_sum_w2_box1` -> `1040_1z_sum`
7. `1040_1e_matches_2441_26` -> `1040_1z_sum`
8. `1040_1f_matches_8839_29` -> `1040_1z_sum`
9. `1040_1g_matches_8919_6` -> `1040_1z_sum`
10. `1040_19_from_schedule8812` -> `1040_21_sum`
11. `1040_20_matches_schedule3_8` -> `1040_21_sum`
12. `1040_18_sum` -> `1040_22_difference`
13. `1040_21_sum` -> `1040_22_difference`
14. `1040_22_difference` -> `1040_24_sum`
15. `1040_23_matches_schedule2_21` -> `1040_24_sum`
16. `1040_25a_sum_w2_withholding` -> `1040_25d_sum`
17. `1040_25b_sum_1099_withholding` -> `1040_25d_sum`
18. `1040_28_from_schedule8812` -> `1040_32_sum`
19. `1040_29_matches_8863_8` -> `1040_32_sum`
20. `1040_31_matches_schedule3_15` -> `1040_32_sum`
21. `1040_25d_sum` -> `1040_33_sum`
22. `1040_32_sum` -> `1040_33_sum`
23. `1040_33_sum` -> `1040_34_difference`
24. `1040_24_sum` -> `1040_34_difference`
25. `1040_24_sum` -> `1040_37_difference`
26. `1040_33_sum` -> `1040_37_difference`
27. `1040_1z_sum` -> `1040_9_sum`
28. `1040_8_matches_schedule1_10` -> `1040_9_sum`

## Auto-Detected Cross-Form Relationship Rules
- `1040_10_matches_schedule1_26` (EQUALS): inputs [`Schedule1:0:26`] -> target `1040:0:10`
- `1040_13_from_8995_or_8995a` (ANY_OF): inputs [`8995:0:line_for_1040_13`, `8995-A:0:line_for_1040_13`] -> target `1040:0:13`
- `1040_17_matches_schedule2_3` (EQUALS): inputs [`Schedule2:0:3`] -> target `1040:0:17`
- `1040_19_from_schedule8812` (EQUALS): inputs [`Schedule8812:0:line_for_1040_19`] -> target `1040:0:19`
- `1040_1a_sum_w2_box1` (SUM): inputs [`W2:*:box1`] -> target `1040:0:1a`
- `1040_1e_matches_2441_26` (EQUALS): inputs [`2441:0:26`] -> target `1040:0:1e`
- `1040_1f_matches_8839_29` (EQUALS): inputs [`8839:0:29`] -> target `1040:0:1f`
- `1040_1g_matches_8919_6` (EQUALS): inputs [`8919:0:6`] -> target `1040:0:1g`
- `1040_20_matches_schedule3_8` (EQUALS): inputs [`Schedule3:0:8`] -> target `1040:0:20`
- `1040_23_matches_schedule2_21` (EQUALS): inputs [`Schedule2:0:21`] -> target `1040:0:23`
- `1040_25a_sum_w2_withholding` (SUM): inputs [`W2:*:box2`] -> target `1040:0:25a`
- `1040_25b_sum_1099_withholding` (SUM): inputs [`1099:*:federal_income_tax_withheld`] -> target `1040:0:25b`
- `1040_28_from_schedule8812` (EQUALS): inputs [`Schedule8812:0:line_for_1040_28`] -> target `1040:0:28`
- `1040_29_matches_8863_8` (EQUALS): inputs [`8863:0:8`] -> target `1040:0:29`
- `1040_31_matches_schedule3_15` (EQUALS): inputs [`Schedule3:0:15`] -> target `1040:0:31`
- `1040_8_matches_schedule1_10` (EQUALS): inputs [`Schedule1:0:10`] -> target `1040:0:8`
