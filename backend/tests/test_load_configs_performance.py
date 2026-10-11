from src.shared.configuration import get_config


def test_get_config_returns_same_instance():
    assert get_config() is get_config() is get_config()


def test_config_fields_are_accessible():
    config = get_config()
    assert config.general.name
    assert config.scheduler.default_timezone
