from pathlib import Path
import re


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "supabase" / "migrations"
EXPECTED_MIGRATIONS = [
    "20261101141750_create_atena_profile_storage.sql",
    "20261108072919_atena_phase17_coach_loop.sql",
    "20261108112443_atena_phase18_program_session_link.sql",
    "20261218080844_privacy_acknowledgement_defaults_to_false.sql",
]


def test_repository_migration_history_matches_applied_supabase_versions():
    files = sorted(path.name for path in MIGRATIONS_DIR.glob("*.sql"))
    assert files == EXPECTED_MIGRATIONS
    versions = [name[:14] for name in files]
    assert len(versions) == len(set(versions))
    assert all(re.fullmatch(r"\d{14}", version) for version in versions)


def test_initial_storage_migration_creates_only_the_two_base_tables_with_rls():
    sql = (MIGRATIONS_DIR / EXPECTED_MIGRATIONS[0]).read_text(encoding="utf-8").lower()
    assert "create table if not exists public.atena_profiles" in sql
    assert "create table if not exists public.atena_training_sessions" in sql
    assert "health_data_consent boolean not null default false" in sql
    assert "alter table public.atena_profiles enable row level security" in sql
    assert "alter table public.atena_training_sessions enable row level security" in sql
    assert not re.search(r"\b(drop\s+table|truncate)\b", sql)


def test_phase17_migration_creates_assessment_and_immutable_program_tables():
    sql = (MIGRATIONS_DIR / EXPECTED_MIGRATIONS[1]).read_text(encoding="utf-8").lower()
    assert "create table if not exists public.atena_movement_assessments" in sql
    assert "create table if not exists public.atena_program_versions" in sql
    assert "alter table public.atena_movement_assessments enable row level security" in sql
    assert "alter table public.atena_program_versions enable row level security" in sql
    assert "revoke all privileges" in sql
    assert not re.search(r"\b(drop\s+table|truncate)\b", sql)


def test_phase18_migration_links_sessions_to_immutable_program_versions():
    sql = (MIGRATIONS_DIR / EXPECTED_MIGRATIONS[2]).read_text(encoding="utf-8").lower()
    assert "add column if not exists program_version_id text" in sql
    assert "references public.atena_program_versions(program_version_id)" in sql
    assert "on delete set null" in sql
    assert not re.search(r"\b(drop\s+table|truncate)\b", sql)


def test_privacy_acknowledgement_default_is_opt_in():
    sql = (MIGRATIONS_DIR / EXPECTED_MIGRATIONS[3]).read_text(encoding="utf-8").lower()
    assert "alter column privacy_acknowledged set default false" in sql
    assert not re.search(r"\\b(drop\\s+table|truncate)\\b", sql)
