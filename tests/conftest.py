import pytest

from app import create_app
from app.extensions import db
from app.models import User
from app.utils import seed_default_categories
from config import TestingConfig


@pytest.fixture
def app():
    app = create_app(TestingConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_user(app):
    user = User(username="alice", email="alice@example.com")
    user.set_password("Secret123")
    db.session.add(user)
    db.session.commit()
    seed_default_categories(user)
    return user


@pytest.fixture
def second_user(app):
    user = User(username="bob", email="bob@example.com")
    user.set_password("BobPass123")
    db.session.add(user)
    db.session.commit()
    seed_default_categories(user)
    return user


def login_as(client, email, password):
    return client.post(
        "/auth/login",
        data={"email_or_username": email, "password": password},
        follow_redirects=True,
    )
