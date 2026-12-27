import pytest
import rag


@pytest.fixture(autouse=True)
def isolate_cooldown(monkeypatch):
    # Each test models a fresh process. Requests within a test share state.
    monkeypatch.setattr(rag,'cooldown',rag.Cooldown())
