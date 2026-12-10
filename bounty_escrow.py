# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import json

import genlayer as gl
from genlayer.types import *


class BountyEscrow(gl.contract.Contract):
    """A minimal bounty escrow where acceptance is decided by GenLayer consensus.

    A poster funds a bounty and describes the deliverable in natural language.
    A worker claims it and submits a description of their work. A panel of
    validators (gl.eq_principle.strict_eq) independently judges whether the
    submission satisfies the task, and only their agreed verdict settles the
    bounty. The contract is a ledger: it tracks the poster, the worker, the
    bounty amount, the task, the submission, and the consensus verdict, and it
    exposes the state via read-only views so the outcome is auditable.
    """

    # ---- state ----
    task: str                       # natural-language deliverable description
    poster: Address                 # who funded the bounty
    worker: Address                 # who claimed it (set on claim)
    bounty: u256                    # bounty amount (ledger, in smallest unit)
    submission: str                 # worker's description of completed work
    state: str                      # created -> claimed -> submitted -> resolved
    verdict: str                    # consensus result: "accepted" | "rejected"
    verdict_reason: str             # short consensus reasoning

    def __init__(self, task_description: str, bounty_amount: int) -> None:
        self.task = task_description
        self.poster = gl.message.sender_address
        self.bounty = bounty_amount
        self.submission = ""
        self.state = "created"
        self.verdict = ""
        self.verdict_reason = ""

    @gl.public.write
    def claim(self) -> None:
        """First worker to call becomes the claimant."""
        assert self.state == "created", "bounty already claimed"
        assert gl.message.sender_address != self.poster, "poster cannot claim own bounty"
        self.worker = gl.message.sender_address
        self.state = "claimed"

    @gl.public.write
    def submit_work(self, work_description: str) -> None:
        """Claimant submits a description of the completed work."""
        assert self.state == "claimed", "bounty must be claimed first"
        assert gl.message.sender_address == self.worker, "only the worker may submit"
        self.submission = work_description
        self.state = "submitted"

    @gl.public.write
    def resolve(self) -> None:
        """Run a consensus panel to judge whether the submission satisfies the task."""
        assert self.state == "submitted", "bounty must be submitted before resolving"

        task = self.task
        submission = self.submission

        # Deterministic prompt built before the non-deterministic block.
        prompt_input = (
            "You are one judge on a panel reviewing a bounty submission.\n"
            "The poster's deliverable requirement is:\n"
            f"\"\"\"{task}\"\"\"\n"
            "The worker's submission describes the completed work as:\n"
            f"\"\"\"{submission}\"\"\"\n"
            "Decide whether the submission satisfies the requirement in substance "
            "(not merely in formatting).\n"
            "Reply with exactly one character and nothing else: "
            "the digit 1 if it satisfies the requirement, the digit 0 if it does not.\n"
        )

        def panel() -> str:
            return gl.nondet.exec_prompt(prompt_input)

        result = gl.eq_principle.strict_eq(panel).strip()
        if result == "1":
            self.verdict = "accepted"
            self.verdict_reason = "consensus accepted the submission"
        else:
            self.verdict = "rejected"
            self.verdict_reason = "consensus rejected the submission"
        self.state = "resolved"

    @gl.public.view
    def get_state(self) -> str:
        return self.state

    @gl.public.view
    def get_verdict(self) -> dict[str, str]:
        return {"verdict": self.verdict, "reason": self.verdict_reason}

    @gl.public.view
    def get_task(self) -> str:
        return self.task
