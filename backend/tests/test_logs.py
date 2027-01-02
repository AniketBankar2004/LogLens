
import pytest
from datetime import datetime, timedelta, timezone

from models import Log, Project


@pytest.fixture
def log_test_data(client, db_session):
    # Register and log in a test user.
    client.post(
        "/api/auth/register",
        json={
            "name": "Log Test User",
            "email": "logtester@example.com",
            "password": "TestPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "logtester@example.com",
            "password": "TestPassword123"
        }
    )

    token = login_response.json()["access_token"]

    # Create a project owned by this user.
    user_id = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    ).json()["id"]

    project = Project(
        name="Log Test Project",
        api_key_hash="test-api-key-hash",
        user_id=user_id
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    project_id = project.id

    # Insert six logs with explicitly assigned IDs.
    base_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    test_logs = [
        Log(
            id=101,
            project_id=project_id,
            ts=base_time,
            service="auth-service",
            level="INFO",
            message="User login successful",
            attributes={"user_id": 101}
        ),
        Log(
            id=102,
            project_id=project_id,
            ts=base_time + timedelta(minutes=10),
            service="auth-service",
            level="ERROR",
            message="Database connection failed",
            stack_trace="ConnectionTimeout: database unavailable",
            attributes={"retry": 3}
        ),
        Log(
            id=103,
            project_id=project_id,
            ts=base_time + timedelta(minutes=20),
            service="payment-service",
            level="WARNING",
            message="Payment processing took longer than expected",
            attributes={"duration_ms": 4500}
        ),
        Log(
            id=104,
            project_id=project_id,
            ts=base_time + timedelta(minutes=30),
            service="payment-service",
            level="ERROR",
            message="Payment transaction failed",
            stack_trace="TransactionError: insufficient funds",
            attributes={"transaction_id": "TXN101"}
        ),
        Log(
            id=105,
            project_id=project_id,
            ts=base_time + timedelta(minutes=40),
            service="user-service",
            level="DEBUG",
            message="Fetching user profile",
            attributes={"user_id": 202}
        ),
        Log(
            id=106,
            project_id=project_id,
            ts=base_time + timedelta(minutes=50),
            service="user-service",
            level="INFO",
            message="User profile fetched successfully",
            attributes={"user_id": 202}
        )
    ]

    db_session.add_all(test_logs)
    db_session.commit()

    return {
        "token": token,
        "project_id": project_id,
        "base_time": base_time
    }


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


# 1. Get all logs
def test_get_logs_success(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 6
    assert data[0]["id"] == 106
    assert data[-1]["id"] == 101


# 2. Filter logs by service
def test_filter_logs_by_service(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={"service": "auth-service"},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert all(log["service"] == "auth-service" for log in data)


# 3. Filter logs by level
def test_filter_logs_by_level(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={"level": "error"},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert all(log["level"] == "ERROR" for log in data)


# 4. Filter logs by date range
def test_filter_logs_by_date_range(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={
            "start_time": "2026-01-01T00:20:00+00:00",
            "end_time": "2026-01-01T00:40:00+00:00"
        },
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 3
    assert {log["id"] for log in data} == {103, 104, 105}


# 5. Test pagination
def test_get_logs_pagination(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={"skip": 1, "limit": 2},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["id"] == 105
    assert data[1]["id"] == 104


# 6. Search logs by message
def test_search_logs_success(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/search",
        params={"q": "database"},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == 102


# 7. Search with service and level filters
def test_search_logs_with_filters(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/search",
        params={
            "q": "failed",
            "service": "payment-service",
            "level": "error"
        },
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == 104


# 8. Search with no matching results
def test_search_logs_no_results(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/search",
        params={"q": "nonexistent message"},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200
    assert response.json() == []


# 9. Get one specific log
def test_get_single_log(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/102",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 102
    assert data["service"] == "auth-service"
    assert data["level"] == "ERROR"
    assert data["stack_trace"] == "ConnectionTimeout: database unavailable"


# 10. Request a nonexistent log
def test_get_nonexistent_log(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/999",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 404


# 11. Get distinct services
def test_get_log_services(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/services",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    assert response.json()["services"] == [
        "auth-service",
        "payment-service",
        "user-service"
    ]


# 12. Get distinct levels
def test_get_log_levels(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/levels",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    assert response.json()["levels"] == [
        "DEBUG",
        "ERROR",
        "INFO",
        "WARNING"
    ]


# 13. Get log statistics
def test_get_log_stats(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/stats",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_logs"] == 6

    assert data["by_level"] == {
        "INFO": 2,
        "ERROR": 2,
        "WARNING": 1,
        "DEBUG": 1
    }

    assert data["by_service"] == {
        "auth-service": 2,
        "payment-service": 2,
        "user-service": 2
    }


# 14. Reject invalid date range
def test_get_logs_invalid_date_range(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={
            "start_time": "2026-01-02T00:00:00+00:00",
            "end_time": "2026-01-01T00:00:00+00:00"
        },
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 400


# 15. Reject invalid pagination limit
def test_get_logs_invalid_limit(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/",
        params={"limit": 101},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 422


# 16. Reject empty search query
def test_search_logs_empty_query(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/logs/search",
        params={"q": ""},
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 422



def test_cannot_access_another_users_project(
    client,
    log_test_data,
    db_session
):
    client.post(
        "/api/auth/register",
        json={
            "name": "Another User",
            "email": "anotheruser@example.com",
            "password": "TestPassword123"
        }
    )

    other_user_login = client.post(
        "/api/auth/login",
        json={
            "email": "anotheruser@example.com",
            "password": "TestPassword123"
        }
    )

    other_token = other_user_login.json()["access_token"]

    other_user_id = client.get(
        "/api/auth/me",
        headers=auth_headers(other_token)
    ).json()["id"]

    other_project = Project(
        name="Private Project",
        api_key_hash="another-test-api-key-hash",
        user_id=other_user_id
    )

    db_session.add(other_project)
    db_session.commit()
    db_session.refresh(other_project)

    response = client.get(
        f"/api/projects/{other_project.id}/logs/",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 404


# Project usage tests

def test_get_project_usage(client, log_test_data):
    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/usage",
        headers=auth_headers(log_test_data["token"])
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_logs"] == 6
    assert data["logs_by_level"] == {
        "INFO": 2,
        "ERROR": 2,
        "WARNING": 1,
        "DEBUG": 1
    }

    assert data["logs_by_service"] == {
        "auth-service": 2,
        "payment-service": 2,
        "user-service": 2
    }

    assert data["first_log_at"] is not None
    assert data["last_log_at"] is not None


def test_get_project_usage_empty_project(client, db_session):
    # Register and log in.
    client.post(
        "/api/auth/register",
        json={
            "name": "Empty Project User",
            "email": "emptyusage@example.com",
            "password": "TestPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "emptyusage@example.com",
            "password": "TestPassword123"
        }
    )

    token = login_response.json()["access_token"]

    user_id = client.get(
        "/api/auth/me",
        headers=auth_headers(token)
    ).json()["id"]

    project = Project(
        name="Empty Project",
        api_key_hash="test-api-key-hash",
        user_id=user_id
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    response = client.get(
        f"/api/projects/{project.id}/usage",
        headers=auth_headers(token)
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_logs"] == 0
    assert data["logs_by_level"] == {}
    assert data["logs_by_service"] == {}
    assert data["first_log_at"] is None
    assert data["last_log_at"] is None


def test_cannot_access_another_users_usage(client, log_test_data):
    client.post(
        "/api/auth/register",
        json={
            "name": "Other Usage User",
            "email": "otherusage@example.com",
            "password": "TestPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "otherusage@example.com",
            "password": "TestPassword123"
        }
    )

    other_token = login_response.json()["access_token"]

    response = client.get(
        f"/api/projects/{log_test_data['project_id']}/usage",
        headers=auth_headers(other_token)
    )

    assert response.status_code == 404

