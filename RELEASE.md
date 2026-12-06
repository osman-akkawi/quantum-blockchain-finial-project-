# v2.5.0 protocol testnet

The v2.5.0 network uses a new genesis hash, network ID, address prefix and signing domains. Use fresh chain data. Old balances do not migrate, and previously signed payments and peers are incompatible. An encrypted backup can restore the original seeds and derive current network addresses. Existing databases are kept separate by the updated defaults.

| Area | v2.5.0 implementation | Remaining production work |
| --- | --- | --- |
| Work and fork choice | Block difficulty is committed in the header and verified against the branch history. Fork choice compares locally computed cumulative work. | Review timestamp and retarget manipulation resistance, tune test parameters, and exercise long divergent branches. |
| Monetary rules | Scheduled 5,000 QL initial subsidy, integer halving every 100,000 blocks, 999,500,000 QL maximum subsidy issuance. Signed per-payment fee with a 1 QL minimum, debited from the sender and paid to the miner. Higher fees are prioritized within the mempool. | Review economic parameters, miner incentives, congestion behavior and anti-spam properties. |
| Disk-backed nodes | Historical block bodies remain in SQLite; startup iterates rows and account history points to compact transaction references. | State and indices grow in memory, restart still replays history, and SQLite history grows on disk. Snapshots for fast sync, pruning and long-run capacity remain outstanding. |
| Privacy | On-device signatures, distinct receiving addresses and encrypted memos. | Amounts and addresses remain visible. Shielded transfer design, implementation and independent review are outstanding. |
| External evidence | Local multi-process tests and a GitHub Actions workflow in the source archive. | Hosted CI results, live independent hosts and a signed third-party audit are outstanding. |

## Consensus parameters

The initial block difficulty is three leading hexadecimal zeros. At each 20-block boundary, compare the previous epoch's timestamp span with 19 × 30 seconds. If the span is below half its target, increase difficulty by one hexadecimal zero. If above twice the target, decrease it by one. The difficulty stays between two and seven zeros. Each valid block contributes 16 raised to its difficulty in chainwork. Equal-work branches resolve to the lower tip hash. Allowed timestamps and bounds are defined in shared/protocol.js. These are development parameters.

The block reward adds integer subsidy and fees. Subsidy is zero starting at epoch 13. Fees transfer existing units and do not increase issuance. The v2.5.0 browser uses the node-advertised minimum fee and includes it in payment review.

## External review scope

Review consensus and timestamp rules, fork adoption during network partitions, the monetary invariant, storage and recovery under interruption, wallet secret handling, and dependency and deployment provenance. A shielded protocol also requires independent review of spend authorization, value conservation, double-spend prevention, proof assumptions and metadata leakage. See MULTISITE-VERIFICATION.md for the external test harness and TEST-RESULTS.md for observed results.
