import pytest

from coach_store import StorageUnavailable, _config, _is_expected_supabase_database_url


PROJECT_REF = "gxgmxvtfkhjfpbtfmmcs"


def test_accepts_the_expected_direct_supabase_host(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", PROJECT_REF)
    url = f"postgresql://postgres:secret@db.{PROJECT_REF}.supabase.co:5432/postgres"
    assert _is_expected_supabase_database_url(url)


def test_accepts_the_expected_supabase_session_pooler(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", PROJECT_REF)
    url = f"postgresql://postgres.{PROJECT_REF}:secret@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
    assert _is_expected_supabase_database_url(url)


def test_accepts_unqualified_pooler_username_before_normalization(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", PROJECT_REF)
    url = "postgresql://postgres:secret@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
    assert _is_expected_supabase_database_url(url)


def test_rejects_a_different_supabase_project(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", PROJECT_REF)
    url = "postgresql://postgres:secret@db.otherproject.supabase.co:5432/postgres"
    assert not _is_expected_supabase_database_url(url)


def test_config_fails_closed_for_a_non_supabase_database(monkeypatch):
    monkeypatch.setenv("ATENA_SUPABASE_PROJECT_REF", PROJECT_REF)
    monkeypatch.setenv("ATENA_DATABASE_URL", "postgresql://user:secret@other-db.example.com:5432/postgres")
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "true")

    with pytest.raises(StorageUnavailable) as error:
        _config()

    assert error.value.reason == "database_project_mismatch"
