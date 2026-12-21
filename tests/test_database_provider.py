"""Regression tests for the hosted PostgreSQL provider allowlist and privacy gates."""

import pytest

import coach_store


def test_neon_postgres_endpoint_is_supported():
    url = "postgresql://atena_user:secret@ep-example.eu-central-1.aws.neon.tech/atena?sslmode=require"
    assert coach_store._is_expected_neon_database_url(url)
    assert coach_store._is_supported_hosted_database_url(url)


def test_neon_pooler_endpoint_is_supported():
    url = "postgresql://atena_user:secret@ep-example-pooler.eu-central-1.aws.neon.tech/atena?sslmode=require"
    assert coach_store._is_expected_neon_database_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://user:secret@neon.tech/db",
        "postgresql://user:secret@fake-neon.tech/db",
        "postgresql://user:secret@neon.tech.attacker.example/db",
        "postgresql://user:secret@not-an-endpoint.neon.tech/db",
        "postgresql://user:secret@ep-example.region.neon.tech/db",
        "postgresql://user:secret@ep-example.region.aws.attacker.neon.tech/db",
        "postgresql://user:secret@ep-example.region.aws.neon.tech:6543/db",
        "https://user:secret@ep-example.neon.tech/db",
        "postgresql://@ep-example.neon.tech/db",
    ],
)
def test_untrusted_or_malformed_neon_urls_are_rejected(url):
    assert not coach_store._is_expected_neon_database_url(url)


def test_existing_supabase_project_remains_supported(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", "gxgmxvtfkhjfpbtfmmcs")
    direct = "postgresql://postgres:secret@db.gxgmxvtfkhjfpbtfmmcs.supabase.co/postgres"
    pooler = "postgresql://postgres.gxgmxvtfkhjfpbtfmmcs:secret@aws-0-eu-central-1.pooler.supabase.com/postgres"
    assert coach_store._is_supported_hosted_database_url(direct)
    assert coach_store._is_supported_hosted_database_url(pooler)


def test_neon_config_is_accepted_only_when_storage_is_explicitly_enabled(monkeypatch):
    url = "postgresql://atena_user:secret@ep-example.eu-central-1.aws.neon.tech/atena?sslmode=require"
    monkeypatch.setenv("ATENA_DATABASE_URL", url)
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "true")
    assert coach_store._config() == url

    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    with pytest.raises(coach_store.StorageUnavailable):
        coach_store._config()


def test_neon_connectivity_configuration_does_not_enable_user_storage(monkeypatch):
    url = "postgresql://atena_user:secret@ep-example.eu-central-1.aws.neon.tech/atena?sslmode=require"
    monkeypatch.setenv("ATENA_DATABASE_URL", url)
    monkeypatch.delenv("ATENA_DATA_STORAGE_ENABLED", raising=False)
    monkeypatch.delenv("ATENA_PRIVACY_NOTICE_APPROVED", raising=False)
    assert coach_store._config(require_enabled=False) == url
    assert not coach_store.storage_enabled()
