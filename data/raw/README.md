# Raw data

| File | Source | Committed? |
|---|---|---|
| `freMTPL2freq.csv.gz` | OpenML data_id 41214 (CASdatasets, Dutang & Charpentier) | no: run `make data` |
| `freMTPL2sev.csv.gz` | OpenML data_id 41215 | no: run `make data` |
| `snb_devkua_annual.csv` | SNB data portal, cube devkua (annual average exchange rates) | yes (open data) |
| `CHECKSUMS.sha256` | SHA-256 of the two freMTPL2 files (deterministic gzip) | yes |
| `download_metadata.json` | retrieval date, URLs, method | yes |

**Licence notice.** freMTPL2freq and freMTPL2sev are part of the R package
CASdatasets, distributed under the GNU General Public License (>= 2); OpenML
lists them as CC0. If you redistribute the CSV files, keep this attribution
and include the GPL-2 text: https://www.gnu.org/licenses/old-licenses/gpl-2.0.txt
