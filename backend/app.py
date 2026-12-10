#!/usr/bin/env python3
"""BountyEscrow — GenLayer 悬赏托管应用后端（FastAPI + genlayer-py）。

A complete GenLayer dApp backend: deploys a BountyEscrow intelligent contract,
reads its state machine, and drives the write path (claim / submit_work /
resolve) through GenLayer consensus on Studio Next (chain 61997).

Run:
    python3 backend/app.py            # listens on http://127.0.0.1:8000
    # frontend: open frontend/index.html

Wallets come from a local config file (poster + worker accounts), matching the
IrisQuant credential layout. Read-only state calls need no wallet.
"""

import json
import sys
import time

# Inject the bundled GenLayer SDK into the interpreter path.
sys.path.insert(0, "/root/.hermes/cache/scratch/gl-venv/lib/python3.14/site-packages")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from genlayer_py import create_client, create_account
from genlayer_py import chains

# ---- config ----
CONFIG_PATH = "/root/workspace/config.json"
CODE_PATH = "/root/.hermes/cache/scratch/genlayer-builder-repo/bounty_escrow.py"
NETWORK = chains.studio_devnet  # Studio Next, chain 61997

# Default contract already deployed (see README "Deployments").
DEFAULT_CONTRACT = "0x27f752ecc4a952004b87Dc6aFBb1306605c11Cf1"

app = FastAPI(title="BountyEscrow backend", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _accounts():
    cfg = json.load(open(CONFIG_PATH))
    return (
        create_account(cfg["accounts"][0]["private_key"]),  # poster
        create_account(cfg["accounts"][1]["private_key"]),  # worker
    )


def _client(account):
    return create_client(chain=NETWORK, account=account)


def _fees(client):
    est = client.estimate_transaction_fees()
    return {
        "distribution": est["distribution"],
        "feeValue": est.get("feeValue") or est.get("fee_value") or 0,
    }


# in-memory pointer to the active contract (updated by /deploy)
ACTIVE = {"address": DEFAULT_CONTRACT}


# ---- models ----
class DeployBody(BaseModel):
    task: str
    bounty: int = 100


class SubmitBody(BaseModel):
    work: str


class AddressBody(BaseModel):
    address: str


# ---- read ----
@app.get("/api/state")
def state():
    poster, _ = _accounts()
    client = _client(poster)
    addr = ACTIVE["address"]
    try:
        s = client.read_contract(address=addr, function_name="get_state", args=[])
        v = client.read_contract(address=addr, function_name="get_verdict", args=[])
        t = client.read_contract(address=addr, function_name="get_task", args=[])
    except Exception as e:
        raise HTTPException(500, f"read failed: {e}")
    return {"address": addr, "state": s, "verdict": v, "task": t}


# ---- write ----
@app.post("/api/deploy")
def deploy(body: DeployBody):
    poster, _ = _accounts()
    client = _client(poster)
    code = open(CODE_PATH).read()
    tx = client.deploy_contract(
        code=code, account=poster, args=[body.task, body.bounty], fees=_fees(client)
    )
    # wait for finalization to resolve the contract address
    client.wait_for_finalization(tx, retries=90, interval=10)
    t = client.get_transaction(tx)
    addr = t.get("to_address")
    ACTIVE["address"] = addr
    return {"tx": str(tx), "address": addr}


@app.post("/api/claim")
def claim(body: AddressBody):
    _, worker = _accounts()
    client = _client(worker)
    addr = body.address or ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="claim", args=[], account=worker, fees=_fees(client)
    )
    client.wait_for_finalization(tx, retries=90, interval=10)
    return {"tx": str(tx)}


@app.post("/api/submit")
def submit(body: SubmitBody, address: str = ""):
    _, worker = _accounts()
    client = _client(worker)
    addr = address or ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="submit_work", args=[body.work],
        account=worker, fees=_fees(client),
    )
    client.wait_for_finalization(tx, retries=90, interval=10)
    return {"tx": str(tx)}


@app.post("/api/resolve")
def resolve(body: AddressBody):
    _, worker = _accounts()
    client = _client(worker)
    addr = body.address or ACTIVE["address"]
    tx = client.write_contract(
        address=addr, function_name="resolve", args=[], account=worker, fees=_fees(client)
    )
    client.wait_for_finalization(tx, retries=120, interval=10)
    v = client.read_contract(address=addr, function_name="get_verdict", args=[])
    return {"tx": str(tx), "verdict": v}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
