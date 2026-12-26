"""Tests for health, signup, login, JWT validation, and server-side RBAC."""

import pytest


@pytest.mark.asyncio
async def test_health_endpoint(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_signup_creates_fan_even_if_role_supplied(client):
    resp = await client.post(
        "/api/auth/signup",
        json={
            "email": "fan1@example.com",
            "password": "password123",
            "name": "Priya",
            "role": "admin",  # Attempt privilege escalation — must be ignored!
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "token" in data and len(data["token"]) > 20
    assert data["user"]["email"] == "fan1@example.com"
    assert data["user"]["name"] == "Priya"
    assert data["user"]["role"] == "fan"


@pytest.mark.asyncio
async def test_duplicate_signup_rejected(client):
    payload = {"email": "dup@example.com", "password": "password123", "name": "Fan"}
    r1 = await client.post("/api/auth/signup", json=payload)
    r2 = await client.post("/api/auth/signup", json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_login_success_and_invalid_rejected(client):
    await client.post(
        "/api/auth/signup",
        json={"email": "fan2@example.com", "password": "password123", "name": "Arjun"},
    )
    good = await client.post(
        "/api/auth/login",
        json={"email": "fan2@example.com", "password": "password123"},
    )
    assert good.status_code == 200
    assert good.json()["user"]["role"] == "fan"
    assert "token" in good.json()

    bad = await client.post(
        "/api/auth/login",
        json={"email": "fan2@example.com", "password": "wrongpassword"},
    )
    assert bad.status_code == 401


@pytest.mark.asyncio
async def test_fan_forbidden_from_admin_simulation_and_admin_allowed(client):
    signup = await client.post(
        "/api/auth/signup",
        json={"email": "regular@example.com", "password": "password123", "name": "Fan"},
    )
    fan_token = signup.json()["token"]

    denied = await client.post(
        "/api/matches/demo/simulate",
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert denied.status_code == 403

    unauth = await client.post("/api/matches/demo/simulate")
    assert unauth.status_code == 401

    admin_login = await client.post(
        "/api/auth/login",
        json={"email": "admin@krikbuzz.test", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]
    assert admin_login.json()["user"]["role"] == "admin"

    allowed = await client.post(
        "/api/matches/demo/simulate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["seq"] == 1
