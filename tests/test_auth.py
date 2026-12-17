import pytest
from streamlit.testing.v1 import AppTest

from creatorops import auth
from creatorops.config import settings


@pytest.fixture(autouse=True)
def users_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "users_path", tmp_path / "users.json")
    return tmp_path / "users.json"


def test_login_accepts_only_the_right_password(users_file):
    auth.add_user("Rawen", "correct horse")
    assert auth.check_login("rawen", "correct horse")
    assert not auth.check_login("rawen", "wrong horse")
    assert not auth.check_login("nobody", "correct horse")
    assert not auth.check_login("nobody", "")
    assert "correct horse" not in users_file.read_text()


def test_short_password_is_refused():
    with pytest.raises(ValueError):
        auth.add_user("rawen", "short")


def log_in(app, password):
    app.text_input[0].input("rawen")
    app.text_input[1].input(password)
    return app.button[0].click().run()


def test_chat_is_hidden_until_login():
    auth.add_user("rawen", "correct horse")
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.chat_input

    log_in(app, "wrong horse")
    assert app.error and not app.chat_input

    log_in(app, "correct horse")
    assert app.chat_input and not app.exception

    app.sidebar.button[0].click().run()
    assert not app.chat_input


def test_without_any_account_the_chat_stays_closed():
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert app.info and not app.chat_input
