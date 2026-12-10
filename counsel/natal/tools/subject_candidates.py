"""MingliGo-aligned subject_candidates adapter."""

from __future__ import annotations

from counsel import mingligo_client


def subject_candidates(**arguments) -> dict:
    """Proxy the MingliGo ``subject_candidates`` API without reshaping facts.

    Counsel publishes the same method name and passes the same input contract.
    The returned candidates remain canonical MingliGo facts, including reasons.
    """
    return mingligo_client.call("subject_candidates", arguments)["data"]
