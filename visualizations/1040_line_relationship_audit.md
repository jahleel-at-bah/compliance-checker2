# Form 1040 (2024) Line-by-Line Relationship Audit

Generated from `reference/irs/2024/f1040--2024.pdf` and `sample_1040_2024_relationship_graph.json`.

Use this to review each 1040 line in order and verify derived relationships.

## Line 1a
- Form text: `1 a Total amount from Form(s) W-2, box 1 (see instructions) . . . . . . . . . . . . . 1a`
- Derived relationship rule(s):
  - `1040_1a_sum_w2_box1` | type: `SUM` | inputs: [`W2:*:box1`] | target: `1040:0:1a`, scope: `cross_form`

## Line 1b
- Form text: `b Household employee wages not reported on Form(s) W-2 . . . . . . . . . . . . . 1b`
- Derived relationship rule(s): **None found**

## Line 1c
- Form text: `c Tip income not reported on line 1a (see instructions) . . . . . . . . . . . . . . 1c`
- Derived relationship rule(s): **None found**

## Line 1d
- Form text: `d Medicaid waiver payments not reported on Form(s) W-2 (see instructions) . . . . . . . . 1d`
- Derived relationship rule(s): **None found**

## Line 1e
- Form text: `e Taxable dependent care benefits from Form 2441, line 26 . . . . . . . . . . . . 1e`
- Derived relationship rule(s):
  - `1040_1e_matches_2441_26` | type: `EQUALS` | inputs: [`2441:0:26`] | target: `1040:0:1e`, scope: `cross_form`

## Line 1f
- Form text: `f Employer-provided adoption benefits from Form 8839, line 29 . . . . . . . . . . . 1f`
- Derived relationship rule(s):
  - `1040_1f_matches_8839_29` | type: `EQUALS` | inputs: [`8839:0:29`] | target: `1040:0:1f`, scope: `cross_form`

## Line 1g
- Form text: `g Wages from Form 8919, line 6 . . . . . . . . . . . . . . . . . . . . . 1g`
- Derived relationship rule(s):
  - `1040_1g_matches_8919_6` | type: `EQUALS` | inputs: [`8919:0:6`] | target: `1040:0:1g`, scope: `cross_form`

## Line 1h
- Form text: `h Other earned income (see instructions) . . . . . . . . . . . . . . . . . . 1h`
- Derived relationship rule(s): **None found**

## Line 1z
- Form text: `z Add lines 1a through 1h . . . . . . . . . . . . . . . . . . . . . . 1z`
- Derived relationship rule(s):
  - `1040_1z_sum` | type: `SUM` | inputs: [`1040:0:1a`, `1040:0:1b`, `1040:0:1c`, `1040:0:1d`, `1040:0:1e`, `1040:0:1f`, `1040:0:1g`, `1040:0:1h`] | target: `1040:0:1z`

## Line 2b
- Form text: `2a Tax-exempt interest . . . 2a b Taxable interest . . . . . 2b`
- Derived relationship rule(s): **None found**

## Line 3b
- Form text: `3a Qualified dividends . . . 3a b Ordinary dividends . . . . . 3b`
- Derived relationship rule(s): **None found**

## Line 4b
- Form text: `4a IRA distributions . . . . 4a b Taxable amount . . . . . . 4b`
- Derived relationship rule(s): **None found**

## Line 5b
- Form text: `5a Pensions and annuities . . 5a b Taxable amount . . . . . . 5b`
- Derived relationship rule(s): **None found**

## Line 6b
- Form text: `6a Social security benefits . . 6a b Taxable amount . . . . . . 6b`
- Derived relationship rule(s): **None found**

## Line 7
- Form text: `7 Capital gain or (loss). Attach Schedule D if required. If not required, check here . . . . . 7`
- Derived relationship rule(s): **None found**

## Line 8
- Form text: `8 Additional income from Schedule 1, line 10 . . . . . . . . . . . . . . . . . 8`
- Derived relationship rule(s):
  - `1040_8_matches_schedule1_10` | type: `EQUALS` | inputs: [`Schedule1:0:10`] | target: `1040:0:8`, scope: `cross_form`

## Line 9
- Form text: `9 Add lines 1z, 2b, 3b, 4b, 5b, 6b, 7, and 8. This is your total income . . . . . . . . . . 9`
- Derived relationship rule(s):
  - `1040_9_sum` | type: `SUM` | inputs: [`1040:0:1z`, `1040:0:2b`, `1040:0:3b`, `1040:0:4b`, `1040:0:5b`, `1040:0:6b`, `1040:0:7`, `1040:0:8`] | target: `1040:0:9`

## Line 10
- Form text: `10 Adjustments to income from Schedule 1, line 26 . . . . . . . . . . . . . . . 10`
- Derived relationship rule(s):
  - `1040_10_matches_schedule1_26` | type: `EQUALS` | inputs: [`Schedule1:0:26`] | target: `1040:0:10`, scope: `cross_form`

## Line 11
- Form text: `11 Subtract line 10 from line 9. This is your adjusted gross income . . . . . . . . . . 11`
- Derived relationship rule(s):
  - `1040_11_difference` | type: `DIFFERENCE` | inputs: [`1040:0:9`, `1040:0:10`] | target: `1040:0:11`

## Line 12e
- Form text: `(No direct PDF row text captured for line 12e)`
- Derived relationship rule(s): **None found**

## Line 13
- Form text: `13 Qualified business income deduction from Form 8995 or Form 8995-A . . . . . . . . . 13`
- Derived relationship rule(s):
  - `1040_13_from_8995_or_8995a` | type: `ANY_OF` | inputs: [`8995:0:line_for_1040_13`, `8995-A:0:line_for_1040_13`] | target: `1040:0:13`, scope: `cross_form`

## Line 13a
- Form text: `(No direct PDF row text captured for line 13a)`
- Derived relationship rule(s): **None found**

## Line 13b
- Form text: `(No direct PDF row text captured for line 13b)`
- Derived relationship rule(s): **None found**

## Line 14
- Form text: `14 Add lines 12 and 13 . . . . . . . . . . . . . . . . . . . . . . . . 14`
- Derived relationship rule(s):
  - `1040_14_sum_subfields` | type: `SUM` | inputs: [`1040:0:12e`, `1040:0:13a`, `1040:0:13b`] | target: `1040:0:14`

## Line 15
- Form text: `15 Subtract line 14 from line 11. If zero or less, enter -0-. This is your taxable income . . . . . 15`
- Derived relationship rule(s):
  - `1040_15_difference` | type: `MAX` | inputs: [`1040:0:11`, `1040:0:14`] | target: `1040:0:15`

## Line 16
- Form text: `16 Tax (see instructions). Check if any from Form(s): 1 8814 2 4972 3 . . 16`
- Derived relationship rule(s): **None found**

## Line 17
- Form text: `17 Amount from Schedule 2, line 3 . . . . . . . . . . . . . . . . . . . . 17`
- Derived relationship rule(s):
  - `1040_17_matches_schedule2_3` | type: `EQUALS` | inputs: [`Schedule2:0:3`] | target: `1040:0:17`, scope: `cross_form`

## Line 18
- Form text: `18 Add lines 16 and 17 . . . . . . . . . . . . . . . . . . . . . . . . 18`
- Derived relationship rule(s):
  - `1040_18_sum` | type: `SUM` | inputs: [`1040:0:16`, `1040:0:17`] | target: `1040:0:18`

## Line 19
- Form text: `19 Child tax credit or credit for other dependents from Schedule 8812 . . . . . . . . . . 19`
- Derived relationship rule(s):
  - `1040_19_from_schedule8812` | type: `EQUALS` | inputs: [`Schedule8812:0:line_for_1040_19`] | target: `1040:0:19`, scope: `cross_form`

## Line 20
- Form text: `20 Amount from Schedule 3, line 8 . . . . . . . . . . . . . . . . . . . . 20`
- Derived relationship rule(s):
  - `1040_20_matches_schedule3_8` | type: `EQUALS` | inputs: [`Schedule3:0:8`] | target: `1040:0:20`, scope: `cross_form`

## Line 21
- Form text: `21 Add lines 19 and 20 . . . . . . . . . . . . . . . . . . . . . . . . 21`
- Derived relationship rule(s):
  - `1040_21_sum` | type: `SUM` | inputs: [`1040:0:19`, `1040:0:20`] | target: `1040:0:21`

## Line 22
- Form text: `22 Subtract line 21 from line 18. If zero or less, enter -0- . . . . . . . . . . . . . . 22`
- Derived relationship rule(s):
  - `1040_22_difference` | type: `MAX` | inputs: [`1040:0:18`, `1040:0:21`] | target: `1040:0:22`

## Line 23
- Form text: `23 Other taxes, including self-employment tax, from Schedule 2, line 21 . . . . . . . . . 23`
- Derived relationship rule(s):
  - `1040_23_matches_schedule2_21` | type: `EQUALS` | inputs: [`Schedule2:0:21`] | target: `1040:0:23`, scope: `cross_form`

## Line 24
- Form text: `24 Add lines 22 and 23. This is your total tax . . . . . . . . . . . . . . . . . 24`
- Derived relationship rule(s):
  - `1040_24_sum` | type: `SUM` | inputs: [`1040:0:22`, `1040:0:23`] | target: `1040:0:24`

## Line 25a
- Form text: `a Form(s) W-2 . . . . . . . . . . . . . . . . . . 25a`
- Derived relationship rule(s):
  - `1040_25a_sum_w2_withholding` | type: `SUM` | inputs: [`W2:*:box2`] | target: `1040:0:25a`, scope: `cross_form`

## Line 25b
- Form text: `b Form(s) 1099 . . . . . . . . . . . . . . . . . . 25b`
- Derived relationship rule(s):
  - `1040_25b_sum_1099_withholding` | type: `SUM` | inputs: [`1099:*:federal_income_tax_withheld`] | target: `1040:0:25b`, scope: `cross_form`

## Line 25c
- Form text: `c Other forms (see instructions) . . . . . . . . . . . . . 25c`
- Derived relationship rule(s): **None found**

## Line 25d
- Form text: `d Add lines 25a through 25c . . . . . . . . . . . . . . . . . . . . . . 25d`
- Derived relationship rule(s):
  - `1040_25d_sum` | type: `SUM` | inputs: [`1040:0:25a`, `1040:0:25b`, `1040:0:25c`] | target: `1040:0:25d`

## Line 26
- Form text: `(No direct PDF row text captured for line 26)`
- Derived relationship rule(s): **None found**

## Line 27
- Form text: `27 Earned income credit (EIC) . . . . . . . . . . . . . . 27`
- Derived relationship rule(s): **None found**

## Line 28
- Form text: `28 Additional child tax credit from Schedule 8812 . . . . . . . . 28`
- Derived relationship rule(s):
  - `1040_28_from_schedule8812` | type: `EQUALS` | inputs: [`Schedule8812:0:line_for_1040_28`] | target: `1040:0:28`, scope: `cross_form`

## Line 29
- Form text: `29 American opportunity credit from Form 8863, line 8 . . . . . . . 29`
- Derived relationship rule(s):
  - `1040_29_matches_8863_8` | type: `EQUALS` | inputs: [`8863:0:8`] | target: `1040:0:29`, scope: `cross_form`

## Line 31
- Form text: `31 Amount from Schedule 3, line 15 . . . . . . . . . . . . 31`
- Derived relationship rule(s):
  - `1040_31_matches_schedule3_15` | type: `EQUALS` | inputs: [`Schedule3:0:15`] | target: `1040:0:31`, scope: `cross_form`

## Line 32
- Form text: `32 Add lines 27, 28, 29, and 31. These are your total other payments and refundable credits . . 32`
- Derived relationship rule(s):
  - `1040_32_sum` | type: `SUM` | inputs: [`1040:0:27`, `1040:0:28`, `1040:0:29`, `1040:0:31`] | target: `1040:0:32`

## Line 33
- Form text: `33 Add lines 25d, 26, and 32. These are your total payments . . . . . . . . . . . . 33`
- Derived relationship rule(s):
  - `1040_33_sum` | type: `SUM` | inputs: [`1040:0:25d`, `1040:0:26`, `1040:0:32`] | target: `1040:0:33`

## Line 34
- Form text: `Refund 34 If line 33 is more than line 24, subtract line 24 from line 33. This is the amount you overpaid . . 34`
- Derived relationship rule(s):
  - `1040_34_difference` | type: `DIFFERENCE` | inputs: [`1040:0:33`, `1040:0:24`] | target: `1040:0:34`

## Line 37
- Form text: `For details on how to pay, go to www.irs.gov/Payments or see instructions . . . . . . . . 37`
- Derived relationship rule(s):
  - `1040_37_difference` | type: `DIFFERENCE` | inputs: [`1040:0:24`, `1040:0:33`] | target: `1040:0:37`
