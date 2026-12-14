#!/usr/bin/env python3
"""BountyEscrow — consensus-judged bounty verdict ledger (FastAPI backend).

A complete GenLayer dApp backend for the BountyEscrow intelligent contract.
It reads the contract's text-verdict ledger state and drives the write path
(claim / submit_work / resolve) plus deploys new instances — all on Studio
Next (chain 61997) through the official genlayer-py SDK.

Honest scope (see README):
- The bounty amount is METADATA only — this contract never holds, transfers,
  or pays any funds, and no tokens are deposited or released by it.
- poster / worker are local accounts read from a JSON file; the worker's
  submission is a text description and the actual external work is NOT
  verified.

Run from the repo root:
    python3 backend/app.py            # http://127.0.0.1:8000

Environment variables (all optional, repo-relative defaults):
    GENLAYER_ACCOUNTS   path to a JSON file {"poster": "0x..", "worker": "0x.."}
                        (default: ./accounts.json — see config.example.json)
    GENLAYER_CONTRACT   path to the contract source to deploy
                        (default: ./bounty_escrow.py)
"""

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from genlayer_py import create_account, create_client, chains

# ---- repo-relative paths (single source of truth) ----
REPO_ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS_PATH = Path(os.environ.get("GENLAYER_ACCOUNTS", str(REPO_ROOT / "accounts.json")))
CODE_PATH = Path(os.environ.get("GENLAYER_CONTRACT", str(REPO_ROOT / "bounty_escrow.py")))

NETWORK = chains.studio_devnet  # Studio Next, chain 61997

# Reference contract already deployed (see README "Deployments").
DEFAULT_CONTRACT = "0xC7b33B5A41Bf6a3AB90bB00c4D7A8914324b14b0"

app = FastAPI(title="BountyEscrow backend", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- accounts ----
def _accounts():
    if not ACCOUNTS_PATH.exists():
        raise HTTPException(
            500,
            f"accounts file not found: {ACCOUNTS_PATH}. Copy config.example.json "
            "to accounts.json and fill in a poster and worker private key "
            "(see README 'Local accounts').",
        )
    cfg = json.loads(ACCOUNTS_PATH.read_text())
    try:
        poster = create_account(cfg["poster"])
        worker = create_account(cfg["worker"])
    except KeyError as e:
        raise HTTPException(
            500,
            f"accounts file {ACCOUNTS_PATH} must contain 'poster' and 'worker' "
            f"private keys (missing {e}). See config.example.json.",
        )
    return poster, worker


def _client(account):
    return create_client(chain=NETWORK, account=account)


def _deploy_fees(client):
    est = client.estimate_transaction_fees()
    return {
        "distribution": est["distribution"],
        "feeValue": est.get("feeValue") or est.get("fee_value") or 0,
    }


def _write_fees(client, addr, fn, args, account):
    est = client.estimate_transaction_fees_for_write(
        address=addr, function_name=fn, account=account, args=args
    )
    return {
        "distribution": est["distribution"],
        "feeValue": est.get("feeValue") or est.get("fee_value") or 0,
    }


# in-memory pointer to the active contract (the ONE valid contract every
# endpoint reads and writes; updated by /api/deploy).
ACTIVE = {"address": DEFAULT_CONTRACT}


# ---- models ----
class DeployBody(BaseModel):
    task: str
    bounty: int = 100  # metadata only — never held or paid


class SubmitBody(BaseModel):
    work: str


# ---- read (the active contract) ----
@app.get("/api/state")
def state():
    poster, _ = _accounts()
    client = _client(poster)
    addr = ACTIVE["address"]
    try:
        d = client.read_contract(address=addr, function_name="get_details", args=[])
    except Exception as e:
        raise HTTPException(500, f"read failed: {e}")
    d["address"] = addr
    return d


# ---- write (all on the same active contract) ----
@app.post("/api/deploy")
def deploy(body: DeployBody):
    poster, _ = _accounts()
    client = _client(poster)
    if not CODE_PATH.exists():
        raise HTTPException(500, f"contract source not found: {CODE_PATH}")
    code = CODE_PATH.read_text()
    tx = client.deploy_contract(
        code=code, account=poster, args=[body.task, body.bounty],
        fees=_deploy_fees(client),
    )
    client.wait_for_finalization(tx, retries=180, interval=5000)
    t = client.get_transaction(tx)
    addr = t.get("to_address")
    if not addr:
        raise HTTPException(500, f"deploy returned no address: {t}")
    ACTIVE["address"] = addr
    return {"tx": str(tx), "address": addr}


@app.post("/api/claim")
def claim():
    _, worker = _accounts()
    client = _client(worker)
    addr = ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="claim", args=[], account=worker,
        fees=_write_fees(client, addr, "claim", [], worker),
    )
    client.wait_for_finalization(tx, retries=180, interval=5000)
    return {"tx": str(tx), "address": addr}


@app.post("/api/submit")
def submit(body: SubmitBody):
    _, worker = _accounts()
    client = _client(worker)
    addr = ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="submit_work", args=[body.work],
        account=worker, fees=_write_fees(client, addr, "submit_work", [body.work], worker),
    )
    client.wait_for_finalization(tx, retries=180, interval=5000)
    return {"tx": str(tx), "address": addr}


@app.post("/api/resolve")
def resolve():
    _, worker = _accounts()
    client = _client(worker)
    addr = ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="resolve", args=[], account=worker,
        fees=_write_fees(client, addr, "resolve", [], worker),
    )
    client.wait_for_finalization(tx, retries=240, interval=5000)
    v = client.read_contract(address=addr, function_name="get_verdict", args=[])
    return {"tx": str(tx), "address": addr, "verdict": v}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
