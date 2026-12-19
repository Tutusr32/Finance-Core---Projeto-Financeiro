import pytest
from pydantic import ValidationError

from core.settings import Settings

REQUIRED_VARIABLES = {
    "SECRET_KEY": "chave-de-teste",
    "DATABASE_URL": "sqlite://",
}


@pytest.fixture
def write_env_file(tmp_path, monkeypatch):
    for field in Settings.model_fields:
        monkeypatch.delenv(field, raising=False)

    monkeypatch.chdir(tmp_path)

    def _write_env_file(variables):
        content = "\n".join(f"{name}={value}" for name, value in variables.items())
        (tmp_path / ".env").write_text(content, encoding="utf-8")

    return _write_env_file


def test_settings_ignores_unknown_variables(write_env_file):
    write_env_file(
        {
            **REQUIRED_VARIABLES,
            "MYSQL_DATABASE": "finance_core",
            "MYSQL_USER": "finance",
            "MYSQL_PASSWORD": "senha",
            "MYSQL_ROOT_PASSWORD": "senha-root",
        }
    )

    settings = Settings()

    assert settings.SECRET_KEY == "chave-de-teste"
    assert settings.DATABASE_URL == "sqlite://"
    assert not hasattr(settings, "MYSQL_DATABASE")


@pytest.mark.parametrize("missing_variable", ["SECRET_KEY", "DATABASE_URL"])
def test_settings_requires_mandatory_variables(write_env_file, missing_variable):
    variables = {
        name: value for name, value in REQUIRED_VARIABLES.items() if name != missing_variable
    }
    write_env_file(variables)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert [item["loc"] for item in error.value.errors()] == [(missing_variable,)]


def test_settings_default_values(write_env_file):
    write_env_file(REQUIRED_VARIABLES)

    settings = Settings()

    assert settings.JWT_ALGORITHM == "HS256"
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 30
    assert settings.ENVIRONMENT == "development"
    assert settings.LOG_LEVEL == "info"
