from app import create_app


def test_health_without_database():
    app = create_app()
    response = app.test_client().get("/api/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"

def test_access_tokens_expire_and_validate_claims(monkeypatch):
    import time
    import jwt
    from bson import ObjectId
    from app import create_access_token, decode_access_token

    monkeypatch.setenv("JWT_SECRET", "test-secret-with-sufficient-length")
    user_id = str(ObjectId())
    token = create_access_token(user_id, "patient")
    payload = decode_access_token(token)
    assert payload["sub"] == user_id
    assert payload["role"] == "patient"
    assert payload["iss"] == "synapse-health-ai"
    assert payload["exp"] - payload["iat"] == 12 * 60 * 60

    expired = jwt.encode(
        {"sub": user_id, "role": "patient", "iat": int(time.time()) - 7200,
         "exp": int(time.time()) - 3600, "iss": "synapse-health-ai"},
        "test-secret-with-sufficient-length", algorithm="HS256"
    )
    try:
        decode_access_token(expired)
        assert False, "Expired token should be rejected"
    except jwt.ExpiredSignatureError:
        pass
