import pytest

from src.publisher import ApprovalRequiredError, assert_publish_allowed


def test_publish_blocked_by_default():
    cfg = {
        "safety": {"dry_run": True},
        "youtube": {"enabled": False, "require_manual_approval": True, "channel_approved_env": False},
    }
    with pytest.raises(ApprovalRequiredError):
        assert_publish_allowed(cfg)


def test_publish_blocked_without_approval_even_when_enabled():
    cfg = {
        "safety": {"dry_run": False},
        "youtube": {"enabled": True, "require_manual_approval": True, "channel_approved_env": False},
    }
    with pytest.raises(ApprovalRequiredError):
        assert_publish_allowed(cfg)
