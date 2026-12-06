# Quantum Ledger v2

A multi-node development testnet with a React wallet and explorer, a Node.js ledger, ML-DSA-65 payment signatures and ML-KEM-768 encrypted payment memos.

## Run on a Windows laptop

Extract the ZIP. Install Node.js 24.22.3 or later. Open **Start-Quantum.cmd** in the extracted project folder. The first run uses internet access to install dependencies. When the console lists three connected nodes, open http://127.0.0.1:4173. The other two explorers use ports 4174 and 4175. Each node keeps its own SQLite data under `data/testnet-3/laptop`. Press Ctrl+C to shut them down. This setup binds to loopback.

For the same local cluster on Linux or macOS, run `npm ci`, `npm run build` and `npm run laptop`.

## Hosted verification from one laptop

The included GitHub Actions workflow runs the build, unit and integration tests, three-process network exercise and Chromium wallet flow in Linux and Windows jobs. A separate Windows job receives the two signed blocks produced by the Linux job and independently replays them. The jobs exchange an artifact. They do not establish a live peer connection between hosted machines.

To use it, put the **contents** of this project directory at the repository root, including `.github/workflows/ledger-tests.yml` on the default branch. Open **Actions → Ledger verification → Run workflow**. Standard hosted runners are free for public repositories; private repositories use the account's included usage and billing settings. The archive contains the current project. Keep generated `data` and wallet backups outside Git.

## Run

Install Node.js 24.22.3 or newer, then run:

```sh
npm ci
npm run build
npm start
```

Open http://127.0.0.1:4173. Create a wallet, export its encrypted backup and mine a test block for 5,000 QL. Create a second wallet in a separate tab, copy its address and download its contact card. In the funded wallet, enter the recipient and amount. If you add a memo, attach the recipient’s contact card. Review, sign and broadcast. Mine another block to confirm the payment. Open the Explorer to inspect the block or the recipient wallet to decrypt its memo.

The node binds to loopback by default. Set `PORT` and `LEDGER_DIR` for a second instance. Each running node needs a separate ledger directory. Configure `PEERS` as a comma-separated list of HTTP(S) origins for automatic chain synchronization and outgoing payment relay. For example, with the first node already running:

```sh
PORT=4174 LEDGER_DIR=data/replica DEMO_MINING=0 PEERS=http://127.0.0.1:4173 npm start
```

Nodes verify branch candidates independently and select the chain with the most cumulative work. Work per block varies as difficulty retargets. Equal-work branches resolve to the lower tip hash. After a reorganization, still-valid displaced payments re-enter the local mempool. The one-time migration from numbered JSON files validates the old chain before writing it to SQLite. SQLite commits each fork change atomically, and the node replays the canonical chain on restart. The SQLite transaction records canonical blocks and the corresponding mempool together. On startup the node verifies saved pending payments. Configured peers retry propagation of pending payments after reconnection. Nodes can validate blocks beyond the former 2,000-block test limit. All peers must use the same network version. The archived Python chain and legacy WIF backups are incompatible with this network.

The manual `npm run sync -- SOURCE TARGET` command still transfers extensions of a shared chain. Configure automatic peers to resolve divergent chains.

## Receiving addresses

Open a fresh receiving address by number in the wallet. Share that address or its contact card with the payer. The same encrypted root backup and receiving number restore the address, decryption key and signing key on another device. Use a different number for different payers and keep a private record of the numbers used. The ledger does not carry a derivation link to the main address. Amounts, payment addresses and transfers between them remain public, and traffic or timing can still correlate activity.

## Five dimensions

| Dimension | Control |
| --- | --- |
| Knowledge | A passphrase derives an AES-256-GCM backup key using PBKDF2-SHA-256 and a random salt. |
| Temporal | A signed expiry height limits the period during which a payment can enter the chain. |
| Network | The network ID is bound to the wallet address, signing domain and block hash. |
| Behavioral | The user reviews the payment in the wallet before local signing. |
| Contextual | The signature commits to the recipient, amount, nonce, expiry and optional encrypted memo. |

The five controls address different risks. They are not five independent factors. Signing keys are generated on-device, held in memory and omitted from node requests. An encrypted backup is required to recover a wallet after closing or refreshing its tab.

## Verification and limits

```sh
npm test
npx playwright-core install chromium --only-shell
npm run test:browser
```

Set `CHROMIUM_PATH` if testing with an existing Chromium executable. The browser test runs against its own local node and disposable wallets.

Transaction amounts, addresses and block history are public. Memo contents are encrypted. Fresh receiving addresses reduce reuse, and on-chain flows and network metadata can still link activity. The demo uses retargeting test difficulty and configured peers. It has no open peer discovery, post-quantum peer transport, shielded balances or external security audit. Use test funds only. Run the wallet locally from trusted source or from a trusted HTTPS origin.

A future shielded protocol must prove spend authorization, value conservation, output range and duplicate-spend prevention without opening payment values. The ledger and wallet would also need encrypted note delivery and independently reviewed proof and commitment assumptions. [MatRiCT+ research](https://doi.org/10.1109/SP46214.2022.9833655) and the [Post-Quantum Zcash research](https://zcash.github.io/pqzcash/index.html) are references for evaluating this work.

## Operations and recovery

- `GET /api/health` reports the height of the running node after successful ledger replay.
- The Explorer searches by block height, confirmed payment ID or address, and can page back through earlier blocks.
- Set `DEMO_MINING=0` when the UI should omit the demo mining endpoint. A separate process can still mine valid blocks on the test network. It needs a public receiving address and never touches the receiving wallet key.

```sh
npm run mine -- http://127.0.0.1:4173 YOUR_QL_ADDRESS 2
npm run snapshot -- backup data/testnet-3/blocks snapshots/first
npm run snapshot -- restore snapshots/first restored-blocks
```

Create the snapshots parent directory before the backup. The backup and restore commands each require a fresh destination directory. Backups use SQLite's online backup and restore verifies the saved checksum, SQLite integrity and ledger replay. These snapshots contain chain state. Keep encrypted wallet backups separately.

For a staging container, the included Dockerfile runs as a non-root user and ships the Vite build with the Node service:

```sh
docker build -t quantum-ledger-staging .
docker run --rm -p 127.0.0.1:4173:4173 -v quantum-ledger:/app/data quantum-ledger-staging
```

See [Release assessment](RELEASE.md) for the original archive comparison and launch blockers.

## Repeat the network and interoperability tests

Run `npm test` and `npm run test:network` on Node.js 24.22.3 or later with support for ML-DSA and ML-KEM in node:crypto. The network test launches three isolated processes on loopback with separate SQLite directories, uses disposable wallets, stops processes with SIGKILL, and checks balances, nonces and transaction lookups after recovery. The interoperability test compares wallet operations with Node's native OpenSSL implementation. The browser suite runs with `npm run test:browser` and a Playwright Chromium installation or CHROMIUM_PATH. Local results are recorded in TEST-RESULTS.md.

## Wallet keys and continuous mining

Open Wallet and use Wallet keys to view the public signing key or temporarily reveal the private signing key of the selected address. The private key hides after 30 seconds or when the window loses focus.

Use Start mining and Stop mining in the Wallet. Closing the Wallet screen or switching the account stops the browser worker. The independent miner supports `npm run mine -- http://127.0.0.1:4173 YOUR_QL_ADDRESS --continuous`. Stop it with Ctrl+C.

## Node controls

Set `SERVE_WALLET=0` to run an API-only node. This lets the operator exclude wallet JavaScript from that node's HTTP responses. A wallet from a trusted distribution still needs a trusted same-origin API gateway when served separately. Set `TLS_KEY_FILE` and `TLS_CERT_FILE` together to enable direct HTTPS, or terminate TLS at an authorized reverse proxy. Manage certificate issuance and renewal separately. Transport TLS authenticates the server by certificate. Peer membership currently remains configured by origin, with no client certificate or peer identity enforcement.

Write requests are limited to 120 per socket address per minute and 600 in aggregate. Unrecognized write routes do not count. When a reverse proxy is used, this node sees the proxy address. Configure client-specific limiting at the proxy. The node does not use client-supplied forwarding headers for quota identity.
