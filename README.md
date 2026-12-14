# genlayer-builder

GenLayer Builder Journey — Intelligent Contracts + a complete dApp
(BountyEscrow: a consensus-judged bounty **verdict ledger**).

## BountyEscrow — consensus-judged bounty verdict ledger

A bounty workflow where acceptance is decided by GenLayer validator consensus,
not an `if/else`. A poster records a bounty and describes the deliverable in
natural language; a worker claims it and submits a text description of their
work; a panel of validators (`gl.eq_principle.strict_eq`) independently judges
whether the submission satisfies the requirement, and only their agreed verdict
is recorded as the final outcome.

### What this contract is — and is not

This is a **text verdict ledger**, not a fund-holding escrow. Three points are
deliberate and should be read as part of the design:

1. **The bounty amount is metadata.** `bounty` records the agreed reward amount
   as a number in the ledger, but the contract never holds, transfers, or pays
   any funds. No tokens or coins are deposited, held, or released.
2. **External work is not verified.** The worker submits a *text description* of
   the completed work; the consensus panel judges only that text against the
   text of the task. Nothing is checked off-chain (no repo, no artifact, no
   delivery receipt).
3. **Accounts are local.** `poster` and `worker` are simply the message senders
   who call the contract, read from a local JSON file by the backend. There is
   no off-chain identity verification and no escrow of funds.

In short: the ledger records *who*, *what*, and *the verdict* — settlement of
any real-world payment is intentionally out of scope.

### State machine

```
created → claimed → submitted → resolved
   │         │          │           └─ verdict: accepted | rejected
```

Roles are enforced on-chain:
- only the claimant may submit work
- the poster cannot claim their own bounty

### Architecture

```
bounty_escrow.py        the intelligent contract (a four-state machine with
                        enforced roles and a strict_eq consensus decision)
backend/app.py          FastAPI + genlayer-py — deploys the contract, reads the
                        ledger, and drives claim / submit_work / resolve
frontend/index.html     single-file UI — renders the live ledger and exposes the
                        deploy / claim / submit / settle controls
index.html              same UI at the repo root (GitHub Pages read-only demo)
```

The backend deploys the included contract from a **repo-relative path**
(`bounty_escrow.py` next to this README, overridable via `GENLAYER_CONTRACT`).
Every endpoint reads and writes the **same active contract** — the address shown
by `GET /api/state` — and `POST /api/deploy` swaps in a freshly deployed
instance as the new active contract.

### Quickstart (from a fresh checkout)

Requirements: Python 3.11+ and `uv` (or pip).

```bash
git clone https://github.com/iris870/genlayer-builder.git
cd genlayer-builder

# 1. install dependencies (genlayer-py + FastAPI)
uv pip install --python $(which python3) genlayer-py fastapi "uvicorn[standard]"

# 2. configure the local poster/worker accounts
cp config.example.json accounts.json
#   edit accounts.json and fill in two private keys:
#     { "poster": "0x...", "worker": "0x..." }
#   (any two EVM accounts work; Studio Next auto-credits the fee deposit,
#    so a 0 GEN balance is fine.)

# 3. run the backend
python3 backend/app.py            # http://127.0.0.1:8000

# 4. open the frontend
python3 -m http.server 8080 --directory frontend
# open http://127.0.0.1:8080  (or http://127.0.0.1:8080/?api=http://127.0.0.1:8000)
```

The frontend first tries the backend at `http://127.0.0.1:8000` (override with
`?api=<base>`). If the backend is unreachable it falls back to a read-only view
of the reference contract via genlayer-js, and the write controls are disabled
with a note to start the backend.

### Local accounts

The backend reads poster/worker keys from a JSON file (default `./accounts.json`,
overridable via `GENLAYER_ACCOUNTS`). Format:

```json
{
  "poster": "0x<poster private key>",
  "worker": "0x<worker private key>"
}
```

`accounts.json` is gitignored — never commit real keys. Roles in the UI:
`POST /api/deploy` signs as the poster; `claim`, `submit`, and `resolve` sign as
the worker (the poster is prevented from claiming its own bounty on-chain).

### API

| Method | Path | Action | Signs as |
|--------|------|--------|----------|
| GET  | /api/state    | read the active contract's full ledger (address, state, task, bounty, poster, worker, submission, verdict) | — (read) |
| POST | /api/deploy   | deploy a new bounty `{task, bounty}`; becomes the active contract | poster |
| POST | /api/claim    | worker claims the active bounty | worker |
| POST | /api/submit   | worker submits work `{work}` | worker |
| POST | /api/resolve  | run the consensus panel; records accepted/rejected | worker |

### Consensus design

`resolve()` builds a deterministic prompt before the non-deterministic block,
then runs `gl.eq_principle.strict_eq` over a **single-token decision (1/0)** —
free-text JSON cannot reach byte-identical validator agreement and would leave
the transaction `undetermined`. The agreed result is then mapped to
`accepted` / `rejected`.

### Deployments

| Contract | Network | Chain ID | Address |
|----------|---------|----------|---------|
| storage | Studio Next | 61997 | 0xb484865952e916F9817d3387aD413764Dc9C281C |
| bounty_escrow | Studio Next | 61997 | 0xC7b33B5A41Bf6a3AB90bB00c4D7A8914324b14b0 |

The bounty_escrow instance above was exercised end-to-end on Studio Next:
`created → claimed → submitted → resolved`, with a real consensus verdict
recorded.

## Contracts

- `storage.py` — minimal storage contract (v0.4.0).
- `llm_erc20.py` — LLM-judged ERC20 token (v0.4.0).
- `bounty_escrow.py` — consensus-judged bounty verdict ledger (v0.4.0).

Source base: [genlayer-studio v0.123.7 examples](https://github.com/genlayerlabs/genlayer-studio/tree/v0.123.7/examples/contracts).
Runner pin: `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` (v0.4.0).
