
import pytest

from models import Project, AlertRule, AlertHistory


@pytest.fixture
def alert_test_data(client, db_session):
    # Register and log in a test user.
    client.post(
        "/api/auth/register",
        json={
            "name": "Alert Test User",
            "email": "alerttester@example.com",
            "password": "TestPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "alerttester@example.com",
            "password": "TestPassword123"
        }
    )

    token = login_response.json()["access_token"]

    user_id = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    ).json()["id"]

    # Create a project.
    project = Project(
        name="Alert Test Project",
        api_key_hash="test-api-key-hash",
        user_id=user_id
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    return {
        "token": token,
        "project_id": project.id
    }


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


# 1. Create alert
def test_create_alert(client, alert_test_data):
    response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={
            "service": "auth-service",
            "level": "ERROR",
            "pattern": "database connection failed",
            "threshold": 5,
            "window_minutes": 10,
            "cooldown_minutes": 15
        },
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 201
    data = response.json()

    assert data["service"] == "auth-service"
    assert data["level"] == "ERROR"
    assert data["threshold"] == 5
    assert data["is_active"] is True
    assert data["id"] is not None


# 2. Reject alert without any condition
def test_create_alert_without_condition(client, alert_test_data):
    response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={
            "threshold": 5,
            "window_minutes": 10
        },
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 400


# 3. List project alerts
def test_get_project_alerts(client, alert_test_data):
    project_id = alert_test_data["project_id"]

    alert = AlertRule(
        project_id=project_id,
        service="payment-service",
        level="ERROR",
        threshold=3,
        window_minutes=5,
        cooldown_minutes=10
    )

    db_session = None
    # Create through the API instead, keeping the fixture isolated.
    response = client.post(
        f"/api/projects/{project_id}/alerts",
        json={"service": "payment-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 201

    response = client.get(
        f"/api/projects/{project_id}/alerts",
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["service"] == "payment-service"


# 4. Get one alert
def test_get_alert(client, alert_test_data):
    create_response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={"service": "auth-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    alert_id = create_response.json()["id"]

    response = client.get(
        f"/api/alerts/{alert_id}",
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 200
    assert response.json()["id"] == alert_id


# 5. Update alert
def test_update_alert(client, alert_test_data):
    create_response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={"service": "auth-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    alert_id = create_response.json()["id"]

    response = client.put(
        f"/api/alerts/{alert_id}",
        json={
            "threshold": 10,
            "window_minutes": 20
        },
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 200
    assert response.json()["threshold"] == 10
    assert response.json()["window_minutes"] == 20


# 6. Toggle alert
def test_toggle_alert(client, alert_test_data):
    create_response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={"service": "auth-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    alert_id = create_response.json()["id"]

    response = client.patch(
        f"/api/alerts/{alert_id}/toggle",
        json={"is_active": False},
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


# 7. Delete alert
def test_delete_alert(client, alert_test_data):
    create_response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={"service": "auth-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    alert_id = create_response.json()["id"]

    response = client.delete(
        f"/api/alerts/{alert_id}",
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 204


# 8. Alert history survives rule deletion
def test_alert_history_survives_rule_deletion(
    client,
    db_session,
    alert_test_data
):
    create_response = client.post(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        json={"service": "auth-service"},
        headers=auth_headers(alert_test_data["token"])
    )

    alert_id = create_response.json()["id"]

    history = AlertHistory(
        project_id=alert_test_data["project_id"],
        alert_rule_id=alert_id,
        matched_count=5,
        message="Five matching errors detected"
    )

    db_session.add(history)
    db_session.commit()

    delete_response = client.delete(
        f"/api/alerts/{alert_id}",
        headers=auth_headers(alert_test_data["token"])
    )

    assert delete_response.status_code == 204

    db_session.refresh(history)

    assert history.alert_rule_id is None
    assert history.message == "Five matching errors detected"


# 9. Get alert history
def test_get_alert_history(client, db_session, alert_test_data):
    project_id = alert_test_data["project_id"]

    history = AlertHistory(
        project_id=project_id,
        matched_count=5,
        message="Five matching errors detected"
    )

    db_session.add(history)
    db_session.commit()

    response = client.get(
        f"/api/projects/{project_id}/alerts/history",
        headers=auth_headers(alert_test_data["token"])
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["matched_count"] == 5


# 10. Reject access to another user's project
def test_cannot_access_another_users_alerts(client, alert_test_data):
    # Register a second user.
    client.post(
        "/api/auth/register",
        json={
            "name": "Other User",
            "email": "otheralertuser@example.com",
            "password": "TestPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "otheralertuser@example.com",
            "password": "TestPassword123"
        }
    )

    other_token = login_response.json()["access_token"]

    response = client.get(
        f"/api/projects/{alert_test_data['project_id']}/alerts",
        headers=auth_headers(other_token)
    )

    assert response.status_code == 404
