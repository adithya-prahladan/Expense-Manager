from app.models import User


def test_registration_and_duplicate_checks(client, app):
    # Register new user
    resp = client.post(
        "/auth/register",
        data={
            "username": "rahul",
            "email": "rahul@example.com",
            "password": "Password1",
            "confirm_password": "Password1",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Welcome!" in resp.data

    with app.app_context():
        u = User.query.filter_by(email="rahul@example.com").first()
        assert u is not None
        assert u.check_password("Password1")
        assert u.password_hash != "Password1"

    # Logout and test duplicate email rejection
    client.post("/auth/logout", follow_redirects=True)
    resp_dup = client.post(
        "/auth/register",
        data={
            "username": "rahul2",
            "email": "rahul@example.com",
            "password": "Password1",
            "confirm_password": "Password1",
        },
        follow_redirects=True,
    )
    assert b"already exists" in resp_dup.data


def test_password_mismatch_validation(client):
    resp = client.post(
        "/auth/register",
        data={
            "username": "mismatch_user",
            "email": "mm@example.com",
            "password": "Password1",
            "confirm_password": "DifferentPassword",
        },
        follow_redirects=True,
    )
    assert b"Passwords must match" in resp.data


def test_login_invalid_and_valid(client, auth_user):
    bad = client.post(
        "/auth/login",
        data={"email_or_username": "alice@example.com", "password": "wrong"},
        follow_redirects=True,
    )
    assert b"Invalid email/username or password" in bad.data

    good = client.post(
        "/auth/login",
        data={"email_or_username": "alice@example.com", "password": "Secret123"},
        follow_redirects=True,
    )
    assert good.status_code == 200
    assert b"Financial Dashboard" in good.data


def test_protected_routes_redirect_to_login(client):
    for path in ["/dashboard", "/income/", "/expenses/", "/budgets/", "/savings/", "/chitty/", "/loans/", "/reports/"]:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]
