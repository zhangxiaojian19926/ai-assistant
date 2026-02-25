import pytest

from src.api import audit as audit_module


def test_audit_redacts_api_key():
    payload = audit_module._redact_mapping({"api_key": "sk-xxxx1234"})

    assert payload["api_key"] == "sk-****1234"


def test_audit_redacts_authorization_header():
    payload = audit_module._redact_mapping({"Authorization": "Bearer sk-abcdef1234"})

    assert payload["Authorization"] == "Bearer sk-****1234"


def test_audit_redacts_password_fields():
    payload = audit_module._redact_mapping(
        {
            "password": "super-secret",
            "passwd": "another-secret",
            "pwd": "third-secret",
        }
    )

    assert payload["password"] != "super-secret"
    assert payload["passwd"] != "another-secret"
    assert payload["pwd"] != "third-secret"


def test_audit_redacts_token_fields():
    payload = audit_module._redact_mapping(
        {
            "token": "tok_abcdef1234",
            "access_token": "acc_abcdef1234",
            "refresh_token": "ref_abcdef1234",
        }
    )

    assert payload["token"] != "tok_abcdef1234"
    assert payload["access_token"] != "acc_abcdef1234"
    assert payload["refresh_token"] != "ref_abcdef1234"


def test_audit_redacts_nested_sensitive_data():
    payload = audit_module._redact_mapping(
        {
            "user": {
                "profile": {"password": "nested-secret"},
                "tokens": [
                    {"access_token": "acc_nested1234"},
                    {"refresh_token": "ref_nested5678"},
                    "safe-value",
                ],
            },
            "events": [{"credential": "cred_9999"}],
        }
    )

    assert payload["user"]["profile"]["password"] != "nested-secret"
    assert payload["user"]["tokens"][0]["access_token"] != "acc_nested1234"
    assert payload["user"]["tokens"][1]["refresh_token"] != "ref_nested5678"
    assert payload["user"]["tokens"][2] == "safe-value"
    assert payload["events"][0]["credential"] != "cred_9999"


def test_audit_redaction_boundaries_short_and_non_string_values():
    payload = audit_module._redact_mapping(
        {
            "token": "abc",
            "password": 123456,
            "safe": None,
        }
    )

    assert isinstance(payload["token"], str)
    assert payload["token"] != "abc"
    assert payload["password"] == "***REDACTED***"
    assert payload["safe"] is None


@pytest.mark.parametrize("size", [100, 1000])
def test_audit_redaction_handles_large_nested_payloads(size: int):
    details = {"items": [{"access_token": f"token-{i:04d}"} for i in range(size)]}

    payload = audit_module._redact_mapping(details)

    assert len(payload["items"]) == size
    assert all(item["access_token"] != f"token-{i:04d}" for i, item in enumerate(payload["items"]))
