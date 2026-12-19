import logging

import pytest

from app.core.errors import ApiError
from app.core.logging import configure_logging
from app.domains.auth.wechat import raise_wechat_error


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
