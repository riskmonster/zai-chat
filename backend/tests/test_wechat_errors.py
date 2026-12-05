import logging

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.logging import configure_logging
from app.services.wechat import raise_wechat_error


@pytest.mark.parametrize("errcode", [40013, 40125, 41002, 41004, 40164])
def test_wechat_credential_errors_are_reported_as_configuration_failures(
    errcode: int,
) -> None:
    with pytest.raises(ApiError) as captured:
        raise_wechat_error({"errcode": errcode, "errmsg": "invalid credential"})

    assert captured.value.status_code == 503
    assert captured.value.code == "WECHAT_CREDENTIALS_INVALID"


@pytest.mark.parametrize("errcode", [40029, 40163])
def test_invalid_or_used_codes_are_reported_as_wx_code_errors(errcode: int) -> None:
    with pytest.raises(ApiError) as captured:
        raise_wechat_error({"errcode": errcode, "errmsg": "invalid code"})

    assert captured.value.status_code == 400
    assert captured.value.code == "WX_CODE_INVALID"


def test_httpx_info_logging_is_disabled_to_avoid_url_credential_leaks() -> None:
    configure_logging()

    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_production_settings_reject_app_id_as_secret() -> None:
    app_id = "wx0b7d4bcc943343c6"
    with pytest.raises(ValidationError, match="WX_APP_SECRET must not equal WX_APP_ID"):
        Settings(
            app_env="production",
            database_url="postgresql+asyncpg://user:pass@localhost:5432/test",
            wx_app_id=app_id,
            wx_app_secret=SecretStr(app_id),
            jwt_secret=SecretStr("x" * 32),
        )
