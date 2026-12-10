# genlayer-builder

GenLayer Builder Journey — Intelligent Contracts + a complete dApp (BountyEscrow).

## BountyEscrow — 共识裁决的悬赏托管 dApp

A bounty escrow where acceptance is decided by GenLayer validator consensus,
not an if/else. A poster funds a bounty and describes the deliverable in natural
language; a worker claims it and submits a description of their work; a panel of
validators (`gl.eq_principle.strict_eq`) independently judges whether the
submission satisfies the requirement, and only their agreed verdict settles the
bounty.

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
backend/app.py        FastAPI + genlayer-py (write path, consensus + fees)
frontend/index.html   single-file UI (state machine + actions)
contracts/*.py        the intelligent contracts
```

The backend drives the write path on **Studio Next (chain 61997)** using the
Python SDK. The frontend calls the backend over a local REST API and renders the
live state machine. Read-only state calls need no wallet; writes are signed by
poster/worker accounts read from a local credential file.

### Run

```bash
# 1. backend (needs genlayer-py installed)
python3 backend/app.py            # http://127.0.0.1:8000

# 2. frontend — just open the file, or serve it
python3 -m http.server 8080 --directory frontend
# open http://127.0.0.1:8080
```

### API

| Method | Path | Action |
|--------|------|--------|
| GET  | /api/state    | read contract state machine + verdict |
| POST | /api/deploy   | deploy a new bounty {task, bounty} |
| POST | /api/claim    | worker claims the bounty |
| POST | /api/submit   | worker submits work {work} |
| POST | /api/resolve  | trigger the consensus panel |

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
| bounty_escrow | Studio Next | 61997 | 0x27f752ecc4a952004b87Dc6aFBb1306605c11Cf1 |

## Contracts

- `storage.py` — minimal storage contract (v0.4.0).
- `llm_erc20.py` — LLM-judged ERC20 token (v0.4.0).
- `bounty_escrow.py` — consensus-judged bounty escrow (v0.4.0).

Source base: [genlayer-studio v0.123.7 examples](https://github.com/genlayerlabs/genlayer-studio/tree/v0.123.7/examples/contracts).
Runner pin: `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` (v0.4.0).
