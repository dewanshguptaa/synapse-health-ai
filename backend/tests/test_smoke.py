from app import create_app


def test_health_without_database():
    app = create_app()
    response = app.test_client().get("/api/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"
