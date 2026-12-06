# Multi-site verification and independent review

## Observed results

The loopback network exercise used three separate processes, separate databases, and a proxy adding 60 ms each way to peer requests. It confirmed 480 payments across 24 wallets over 20 rounds, including node shutdown and recovery. Final balances, nonces, and tip matched. The HTTP submission p95 was 133 ms, and the full scenario took 30.73 seconds. These figures are local measurements.

A second exercise ran the site verifier against three local node endpoints. It independently validated each endpoint's block and confirmed the same canonical hash. All seven existing test groups passed. npm audit reported no known runtime dependency advisories during the check.

## Running on separate hosts

Deploy the same build on separately operated, authorized hosts with distinct persistent databases. Use HTTPS origins via the infrastructure's ingress and configure each node with the other origins through PEERS. Use a test network with disposable wallets. After confirming test transfers, run:

```bash
npm run test:sites -- https://node-a.example https://node-b.example https://node-c.example
```

The verifier replays each site's chain through their common height and checks agreement at every height. Record provider and region independently. Endpoint agreement alone does not establish physical separation. Repeat during and after a planned partition and use a separately agreed observation window for any availability or finality claim.

## Independent review scope

Supply the exact archive hash, dependency lockfile, protocol rules, operating assumptions and test evidence to an independent reviewer. Review should cover issuance and balance invariants, crash recovery and reorganization, peer trust and resource bounds, wallet secret handling and backup recovery, and cryptographic implementation and interoperability. Track report findings and their independent retests against the release hash. The local test results constitute developer verification.

## Ethereum comparison

Quantum Ledger uses a fixed test proof-of-work target and a payment ledger. Ethereum's documented stack has a contract execution client, JSON-RPC, a separate proof-of-stake consensus client and validator-based finality. This release has no equivalent contract runtime, staking or consensus finality. Its local payment timings cannot establish superiority. Compare only equivalent workloads and confirmation guarantees in comparable public network conditions.

Ethereum references: https://ethereum.org/developers/docs/nodes-and-clients/node-architecture/ and https://ethereum.org/developers/docs/consensus-mechanisms/pos/
