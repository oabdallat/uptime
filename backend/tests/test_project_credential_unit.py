from datetime import datetime, timedelta, timezone

from src.application.common.credential_support import (
    env_file_name,
    format_env_file,
    format_env_value,
)
from src.domain.entities.project_credential import ProjectCredential, normalize_notify_days
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.enums.credential_status_enum import CredentialStatusEnum

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc)


def _credential(expires_in: timedelta | None, notify: tuple[int, ...] = (14, 7, 3, 1)) -> ProjectCredential:
    return ProjectCredential.create(
        kind=CredentialKindEnum.CERTIFICATE,
        name="API_KEY",
        value="s3cret",
        expires_at=None if expires_in is None else NOW + expires_in,
        notify_days_before=list(notify),
    )


# region Status

def test_a_credential_without_expiry_never_needs_attention():
    credential = _credential(None)
    assert credential.status(NOW) is CredentialStatusEnum.NO_EXPIRY
    assert credential.days_left(NOW) is None
    assert credential.due_notification_threshold(NOW) is None


def test_status_follows_the_largest_reminder_threshold():
    assert _credential(timedelta(days=30)).status(NOW) is CredentialStatusEnum.OK
    assert _credential(timedelta(days=14)).status(NOW) is CredentialStatusEnum.EXPIRING
    assert _credential(timedelta(seconds=-1)).status(NOW) is CredentialStatusEnum.EXPIRED


def test_days_left_rounds_up_so_the_last_day_still_counts_as_one():
    assert _credential(timedelta(hours=3)).days_left(NOW) == 1
    assert _credential(timedelta(days=2, hours=1)).days_left(NOW) == 3


# endregion Status

# region Reminders

def test_nothing_is_due_before_the_first_threshold():
    assert _credential(timedelta(days=20)).due_notification_threshold(NOW) is None


def test_each_threshold_fires_once_then_only_a_smaller_one_does():
    credential = _credential(timedelta(days=10))
    assert credential.due_notification_threshold(NOW) == 14
    credential.mark_notified(14)
    assert credential.due_notification_threshold(NOW) is None

    later = NOW + timedelta(days=4)  # 6 days left: 7 is now reached
    assert credential.due_notification_threshold(later) == 7
    credential.mark_notified(7)
    assert credential.due_notification_threshold(later) is None

    expired = NOW + timedelta(days=11)
    assert credential.due_notification_threshold(expired) == 0
    credential.mark_notified(0)
    assert credential.due_notification_threshold(expired) is None


def test_a_credential_added_late_gets_only_the_closest_reminder():
    assert _credential(timedelta(days=2)).due_notification_threshold(NOW) == 3


def test_without_early_reminders_it_still_notifies_on_the_expiry_day():
    credential = _credential(timedelta(days=1), notify=())
    assert credential.due_notification_threshold(NOW) is None
    assert credential.status(NOW) is CredentialStatusEnum.OK

    expired = NOW + timedelta(days=2)
    assert credential.due_notification_threshold(expired) == 0
    credential.mark_notified(0)
    assert credential.due_notification_threshold(expired) is None


def test_rotating_or_moving_the_expiry_starts_the_reminders_over():
    credential = _credential(timedelta(days=2))
    credential.mark_notified(3)

    credential.rotate(value="new", rotated_at=NOW)
    assert credential.last_notified_days is None
    assert credential.rotated_at == NOW
    assert credential.value == "new"

    credential.mark_notified(3)
    credential.update_details(
        name="API_KEY", notes=None, expires_at=NOW + timedelta(days=60),
        notify_days_before=[14, 7], subject=None, issuer=None, fingerprint_sha256=None,
    )
    assert credential.last_notified_days is None


def test_thresholds_are_deduplicated_sorted_and_bounded():
    assert normalize_notify_days([1, 7, 7, 3, 0, 400, 14]) == [14, 7, 3, 1]


# endregion Reminders

# region Storage

def test_the_value_is_stored_encrypted_and_read_back():
    credential = _credential(None)
    assert credential.has_value
    assert credential.value == "s3cret"
    assert "s3cret" not in (credential._value or "")


# endregion Storage

# region .env export

def test_plain_values_stay_bare_and_others_are_single_quoted():
    assert format_env_value("abc123_-./:") == "abc123_-./:"
    assert format_env_value("has space & $dollar") == "'has space & $dollar'"
    assert format_env_value("") == "''"


def test_values_with_quotes_or_newlines_use_escaped_double_quotes():
    assert format_env_value("it's") == '"it\'s"'
    assert format_env_value('say "hi"\nbye') == '"say \\"hi\\"\\nbye"'
    assert format_env_value("back\\slash'") == '"back\\\\slash\'"'


def test_env_file_lists_every_secret_under_a_header():
    content = format_env_file(
        project_name="Prod API",
        environment_name="Staging",
        secrets=[("DB_URL", "postgres://u:p@h/db"), ("TOKEN", "a b")],
        exported_at=NOW,
    )
    lines = content.splitlines()
    assert lines[0] == "# Prod API / Staging"
    assert "DB_URL=postgres://u:p@h/db" in lines
    assert "TOKEN='a b'" in lines
    assert content.endswith("\n")


def test_env_file_name_is_safe():
    assert env_file_name("Staging EU") == "staging-eu.env"
    assert env_file_name("../../etc") == "etc.env"
    assert env_file_name("???") == "environment.env"


# endregion .env export


def test_dollar_and_backtick_are_left_alone_because_parsers_keep_the_backslash():
    assert format_env_value("it's $HOME `id`") == "\"it's $HOME `id`\""


def test_a_trailing_newline_is_never_dropped_by_the_bare_shortcut():
    assert format_env_value("abc\n") == '"abc\\n"'

