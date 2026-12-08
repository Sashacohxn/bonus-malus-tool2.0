| # | Table | Step | Rows before | Rows after | Note |
|---|---|---|---:|---:|---|
| 1 | freq | Raw freMTPL2freq (OpenML 41214) | 678,013 | 678,013 |  |
| 2 | sev | Raw freMTPL2sev (OpenML 41215) | 26,639 | 26,639 |  |
| 3 | freq | Drop duplicate IDpol | 678,013 | 678,013 |  |
| 4 | freq | Strip quotes from VehGas labels | 678,013 | 678,013 |  |
| 5 | freq | Drop low-IDpol artefact block (IDpol <= 24,951) | 678,013 | 668,626 | every policy in the block has ClaimNb >= 1; 9,942 claims removed |
| 6 | freq | Drop non-positive exposure | 668,626 | 668,626 |  |
| 7 | freq | Cap exposure at 1 year | 668,626 | 668,626 | 1,224 rows capped |
| 8 | freq | Cap ClaimNb at 4 | 668,626 | 668,626 | 8 rows capped; total claims 26,160 -> 26,121 |
| 9 | sev | Keep ClaimAmount > 0 | 26,639 | 26,639 |  |
| 10 | sev | Inner join with cleaned frequency table | 26,639 | 26,137 | drops claims of policies absent from freMTPL2freq and of the artefact block |
