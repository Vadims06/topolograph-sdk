import pytest

from topolograph import Topolograph


def test_a_password_sign_in_warns_and_a_token_does_not(recwarn):
    Topolograph(url="http://localhost", token="token")
    assert not recwarn.list

    with pytest.warns(DeprecationWarning, match="use an API token"):
        client = Topolograph(url="http://localhost", username="user", password="password")

    assert client.session.auth == ("user", "password")
