# Scale configuration files

Each `*.yaml` file in this folder describes one bonus-malus scale. The app and
the pipeline load every file automatically: **adding an insurer needs no code
change**. The same schema is used for the "custom YAML upload" in the app.

| Field | Type | Meaning |
|---|---|---|
| `id` | string | short unique identifier, e.g. `allianz_t` |
| `name` | string | display name |
| `insurer` | string | insurer name |
| `status` | `verified` \| `partially_verified` \| `hypothetical` \| `placeholder` | `placeholder` files hold `TODO(verify)` markers and are never used in computations |
| `n_levels` | int (optional) | number of levels L; must equal the length of `percentages` |
| `percentages` | list of numbers | premium of levels 1..L in % of the base premium (level 1 = best) |
| `levels_up_per_claim` | int >= 0 | levels added per reported claim (s) |
| `levels_down_per_claim_free_year` | int >= 0 | levels removed after a claim-free year |
| `reimbursement_deadline_days` | int or null | contractual deadline to reimburse a claim and cancel the malus |
| `reimbursement_deadline_event` | string | event that starts the deadline |
| `protection` | mapping | `available` (bool), `claims_covered_per_period` (int), `effect`, `eligibility`, `price` (text) |
| `source` | mapping | `document`, `edition`, `url`, `retrieved_on` (ISO date) |
| `notes` | list of strings | rules worth knowing (observation period, exemptions, ...) |
| `todo_verify` | list of strings | items that must still be checked by hand |

Minimal example (hypothetical, for testing the upload):

```yaml
id: my_scale
name: "My insurer"
insurer: "Example"
status: hypothetical
percentages: [40, 50, 60, 70, 80, 90, 100, 130, 160, 200]
levels_up_per_claim: 3
levels_down_per_claim_free_year: 1
reimbursement_deadline_days: 30
protection: {available: true, claims_covered_per_period: 1}
source: {url: "https://example.org", retrieved_on: "2026-11-25"}
```
