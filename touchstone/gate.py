"""Promotion gate, plan sections 3.5 and 7, Slice 8.

The gate has one named mode in v1, closed, under the interim rule.
In closed mode the promote verdict has no reachable path and every
attempt, of either record kind, with or without evidence, is
recorded with verdict refuse and the reason that the pass
conditions are not decided. The pass conditions that would open
the mode stand carried at S6-C12, NOT DECIDED under N-016, and in
this same passage the signed-anchor rule itself stands NOT DECIDED
under N-016. A refusal under this rule is a record, not a failure
of the candidate or the draft.
"""

GATE_MODE = "closed"

REFUSE_REASON = "the pass conditions are not decided"


def verdict_for_attempt(subject=None, subject_id=None,
                        replay_run_id=None, reviewer_id=None,
                        review_record_id=None):
    """The gate verdict for one attempt in the closed mode.

    Every attempt is refuse in this mode, with or without
    evidence. Where the attempt names no replay run, the missing
    evidence is named in the reason beside the mode reason.
    """
    reason = REFUSE_REASON
    if replay_run_id is None:
        reason = reason + "; no replay run named"
    if subject == "standard" and review_record_id is None:
        reason = reason + "; no gated review record named"
    return {"verdict": "refuse", "reason": reason}
