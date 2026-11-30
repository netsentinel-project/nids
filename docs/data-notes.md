# Data Notes — Corrected CIC-IDS-2017 (`data/raw/*.csv`)

Inspected the 5 raw CSV files in `data/raw/` (Engelen et al. corrected CIC-IDS-2017).

## Files and Row Counts

All 5 files are UTF-8 encoded and share the exact same 91-column header:

| File | Rows | `inf` rows | `NaN` rows | Timestamp range |
|---|---:|---:|---:|---|
| `friday.csv` | 547,557 | 0 | 0 | `2017-07-07 11:59:50.315195` – `2017-07-07 20:02:40.977798` |
| `monday.csv` | 371,624 | 3 | 0 | `2017-07-03 11:55:58.598308` – `2017-07-03 20:01:34.352593` |
| `thursday.csv` | 362,076 | 1 | 0 | `2017-07-06 11:59:00.490140` – `2017-07-06 20:04:36.513760` |
| `tuesday.csv` | 322,078 | 0 | 0 | `2017-07-04 11:53:44.398274` – `2017-07-04 20:00:30.041663` |
| `wednesday.csv` | 496,641 | 1 | 0 | `2017-07-05 11:42:42.084372` – `2017-07-05 20:10:14.557249` |
| **Total** | **2,099,976** | **5** | **0** | `2017-07-03 11:55:58.598308` – `2017-07-07 20:10:14.557249` |

## Timestamp Format

- Column `Timestamp` (`timestamp`) uses `%Y-%m-%d %H:%M:%S.%f` (microsecond precision, e.g. `2017-07-07 11:59:50.315195`).
- All 2,099,976 timestamps parse cleanly (`0` parse failures).
- **Important:** Rows inside each CSV are **not strictly sorted by timestamp** (e.g. `friday.csv` row 4 is earlier than row 3). Time-blocked splitting must explicitly sort by `timestamp`.

## Label Values and Counts

| Label | Count | Category |
|---|---:|---|
| `BENIGN` | 1,582,566 | Benign |
| `Portscan` | 159,066 | Attack |
| `DoS Hulk` | 158,468 | Attack |
| `DDoS` | 95,144 | Attack |
| `Infiltration - Portscan` | 71,767 | Attack |
| `DoS GoldenEye` | 7,567 | Attack |
| `FTP-Patator` | 3,972 | Attack |
| `DoS Slowloris` | 3,859 | Attack |
| `SSH-Patator` | 2,961 | Attack |
| `DoS Slowhttptest` | 1,740 | Attack |
| `Botnet` | 736 | Attack |
| `Web Attack - Brute Force` | 73 | Attack |
| `Infiltration` | 36 | Attack |
| `Web Attack - XSS` | 18 | Attack |
| `Web Attack - SQL Injection` | 13 | Attack |
| `Heartbleed` | 11 | Attack |
| `Botnet - Attempted` | 4,067 | Attempted |
| `DoS Slowhttptest - Attempted` | 3,368 | Attempted |
| `DoS Slowloris - Attempted` | 1,847 | Attempted |
| `Web Attack - Brute Force - Attempted` | 1,292 | Attempted |
| `Web Attack - XSS - Attempted` | 655 | Attempted |
| `DoS Hulk - Attempted` | 581 | Attempted |
| `DoS GoldenEye - Attempted` | 80 | Attempted |
| `Infiltration - Attempted` | 45 | Attempted |
| `SSH-Patator - Attempted` | 27 | Attempted |
| `FTP-Patator - Attempted` | 12 | Attempted |
| `Web Attack - SQL Injection - Attempted` | 5 | Attempted |

- Benign: `1,582,566` · Non-attempted attacks: `505,431` · Attempted attacks: `11,979`.
- Note spelling: `Portscan` (lowercase `s`) and `Infiltration - Portscan` (separate family from `Portscan`).

## Columns After Normalisation (91 total)

### Dropped from Features (`config.DROP_COLUMNS`) — 7 columns
- `id`: sequential integer row identifier (`1, 2, 3, ...`) — would leak file/row order if kept as numeric feature.
- `flow_id`: string 5-tuple identifier (`Flow ID`).
- `src_ip`, `dst_ip`: string IP addresses (`Src IP`, `Dst IP`).
- `src_port`, `dst_port`: integer port numbers (`Src Port`, `Dst Port`) — dropped per `docs/decisions.md` to avoid dataset artifacts.
- `attempted_category`: integer metadata (`Attempted Category`, `-1` for non-attempted and `0..6` for attempted flows) — label leakage if kept as numeric feature.

### Metadata Retained (not features) — 2 raw + 3 derived
- `timestamp` (datetime64), `label` (string), plus derived `family` (string), `is_attack` (int8), `is_attempted` (int8).

### Numeric Features Retained (82 columns, `float32`)
`protocol`, `flow_duration`, `total_fwd_packet`, `total_bwd_packets`, `total_length_of_fwd_packet`, `total_length_of_bwd_packet`, `fwd_packet_length_max`, `fwd_packet_length_min`, `fwd_packet_length_mean`, `fwd_packet_length_std`, `bwd_packet_length_max`, `bwd_packet_length_min`, `bwd_packet_length_mean`, `bwd_packet_length_std`, `flow_bytes_s`, `flow_packets_s`, `flow_iat_mean`, `flow_iat_std`, `flow_iat_max`, `flow_iat_min`, `fwd_iat_total`, `fwd_iat_mean`, `fwd_iat_std`, `fwd_iat_max`, `fwd_iat_min`, `bwd_iat_total`, `bwd_iat_mean`, `bwd_iat_std`, `bwd_iat_max`, `bwd_iat_min`, `fwd_psh_flags`, `bwd_psh_flags`, `fwd_urg_flags`, `bwd_urg_flags`, `fwd_rst_flags`, `bwd_rst_flags`, `fwd_header_length`, `bwd_header_length`, `fwd_packets_s`, `bwd_packets_s`, `packet_length_min`, `packet_length_max`, `packet_length_mean`, `packet_length_std`, `packet_length_variance`, `fin_flag_count`, `syn_flag_count`, `rst_flag_count`, `psh_flag_count`, `ack_flag_count`, `urg_flag_count`, `cwr_flag_count`, `ece_flag_count`, `down_up_ratio`, `average_packet_size`, `fwd_segment_size_avg`, `bwd_segment_size_avg`, `fwd_bytes_bulk_avg`, `fwd_packet_bulk_avg`, `fwd_bulk_rate_avg`, `bwd_bytes_bulk_avg`, `bwd_packet_bulk_avg`, `bwd_bulk_rate_avg`, `subflow_fwd_packets`, `subflow_fwd_bytes`, `subflow_bwd_packets`, `subflow_bwd_bytes`, `fwd_init_win_bytes`, `bwd_init_win_bytes`, `fwd_act_data_pkts`, `fwd_seg_size_min`, `active_mean`, `active_std`, `active_max`, `active_min`, `idle_mean`, `idle_std`, `idle_max`, `idle_min`, `icmp_code`, `icmp_type`, `total_tcp_flow_time`.

## Surprising Findings

1. **`id` and `Attempted Category` are numeric columns in the CSVs:** Unlike the original UNB CIC-IDS-2017 CSVs, Engelen et al. added an integer `id` column and an integer `Attempted Category` column (`-1` vs `0..6`). Both must be explicitly dropped so they are not treated as numeric features.
2. **Additional corrected-dataset features:** Compared to the original 78-feature UNB release, there are 82 numeric features (including `protocol`, `fwd_rst_flags`, `bwd_rst_flags`, `icmp_code`, `icmp_type`, `total_tcp_flow_time`, and no duplicate `Fwd Header Length.1` column). Note `icmp_code` and `icmp_type` use `-1` as a sentinel for non-ICMP flows.
3. **Only 5 `inf` rows and 0 `NaN` rows:** Very clean compared to the original UNB CSVs, though `inf` rows still occur in `monday.csv` (3), `thursday.csv` (1), and `wednesday.csv` (1).
4. **Timestamps are out of order within files:** Sorting by `timestamp` in `make-splits` is required for a genuine time-blocked split.
