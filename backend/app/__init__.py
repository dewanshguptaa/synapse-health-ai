import os
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from bson import ObjectId
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_socketio import SocketIO, join_room, emit
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.security import generate_password_hash, check_password_hash

socketio = SocketIO(cors_allowed_origins=[], async_mode="threading")
TOKEN_ISSUER = "synapse-health-ai"
TOKEN_LIFETIME = timedelta(hours=12)


def create_access_token(user_id, role):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "role": role, "iat": now,
         "exp": now + TOKEN_LIFETIME, "iss": TOKEN_ISSUER},
        os.environ["JWT_SECRET"], algorithm="HS256"
    )


def decode_access_token(token):
    return jwt.decode(
        token, os.environ["JWT_SECRET"], algorithms=["HS256"],
        issuer=TOKEN_ISSUER, options={"require": ["exp", "iat", "sub", "role", "iss"]}
    )


def serialize(doc):
    if not doc:
        return doc
    result = dict(doc)
    result["id"] = str(result.pop("_id"))
    for key, value in list(result.items()):
        if isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
    result.pop("password_hash", None)
    return result


def token_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        scheme, separator, token = header.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = decode_access_token(token.strip())
            if not ObjectId.is_valid(payload["sub"]) or payload["role"] not in ("patient", "doctor"):
                raise jwt.InvalidTokenError("Invalid token claims")
            g.user_id = payload["sub"]
            g.role = payload["role"]
        except (jwt.InvalidTokenError, KeyError):
            return jsonify({"error": "Invalid or expired token"}), 401
        return fn(*args, **kwargs)
    return wrapped


def create_app():
    app = Flask(__name__)
    origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
    CORS(app, resources={r"/api/*": {"origins": [origin]}})
    socketio.init_app(app, cors_allowed_origins=[origin])
    app.config["JSON_SORT_KEYS"] = False

    mongo = None
    db = None
    uri = os.getenv("MONGODB_URI")
    if uri:
        mongo = MongoClient(uri, serverSelectionTimeoutMS=5000)
        db = mongo[os.getenv("MONGODB_DB", "synapse_health_ai")]
    app.extensions["mongo_db"] = db
    if db is not None:
        # Enforce one account per normalized email address. Replace an older
        # non-unique index with the same name before creating the unique index.
        indexes = {index["name"]: index for index in db.users.list_indexes()}
        email_index = indexes.get("email_unique")
        if email_index and (
            dict(email_index.get("key", {})) != {"email": 1}
            or not email_index.get("unique", False)
        ):
            db.users.drop_index("email_unique")
        db.users.create_index("email", unique=True, name="email_unique")

    def collection(name):
        if db is None:
            raise RuntimeError("Database is not configured. Set MONGODB_URI.")
        return db[name]

    @app.get("/api/health")
    def health():
        database = "not_configured"
        if db is not None:
            try:
                mongo.admin.command("ping")
                database = "connected"
            except PyMongoError:
                database = "unavailable"
        return jsonify({"status": "ok", "database": database, "service": "Synapse Health AI API"})

    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True) or {}
        name, email, password = (str(data.get(k, "")).strip() for k in ("name", "email", "password"))
        role = "patient"
        if not name or "@" not in email or len(password) < 10 :
            return jsonify({"error": "Provide name, valid email, password (at least 10 characters)."}), 400
        users = collection("users")
        normalized = email.lower()
        if users.find_one({"email": normalized}):
            return jsonify({"error": "An account with this email already exists."}), 409
        user_id = users.insert_one({"name": name, "email": normalized, "role": role,
                                    "password_hash": generate_password_hash(password),
                                    "created_at": datetime.now(timezone.utc)}).inserted_id
        token = create_access_token(user_id, role)
        return jsonify({"token": token, "user": {"id": str(user_id), "name": name, "email": normalized, "role": role}}), 201

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).lower().strip()
        password = str(data.get("password", ""))
        user = collection("users").find_one({"email": email})
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid email or password"}), 401
        token = create_access_token(user["_id"], user["role"])
        return jsonify({"token": token, "user": serialize(user)})

    @app.get("/api/me")
    @token_required
    def me():
        user = collection("users").find_one({"_id": ObjectId(g.user_id)})
        return (jsonify({"user": serialize(user)}), 200) if user else (jsonify({"error": "User not found"}), 404)

    @app.post("/api/symptoms/assess")
    @token_required
    def assess_symptoms():
        if g.role != "patient":
            return jsonify({"error": "Only patient accounts can submit symptom assessments."}), 403
        data = request.get_json(silent=True) or {}
        symptoms = str(data.get("symptoms", "")).strip()
        if len(symptoms) < 5 or len(symptoms) > 2000:
            return jsonify({"error": "Describe your symptoms in 5–2000 characters."}), 400
        text = symptoms.lower()
        emergency_terms = ["chest pain", "can't breathe", "cannot breathe", "difficulty breathing", "severe bleeding", "unconscious", "stroke", "face drooping", "suicidal", "overdose"]
        urgent_terms = ["high fever", "severe pain", "worsening", "persistent vomiting", "dehydration", "blood in stool"]
        if any(term in text for term in emergency_terms):
            level = "emergency"
            guidance = "Potential emergency warning sign detected. Contact local emergency services or go to the nearest emergency department now. Do not wait for an online assessment."
        elif any(term in text for term in urgent_terms):
            level = "urgent"
            guidance = "Consider prompt, same-day assessment by a qualified healthcare professional, especially if symptoms are worsening."
        else:
            level = "routine"
            guidance = "This tool cannot determine the cause. Arrange a consultation with a qualified clinician, particularly if symptoms persist, worsen, or concern you."
        record = {"user_id": ObjectId(g.user_id), "symptoms": symptoms, "triage_level": level,
                  "guidance": guidance, "disclaimer": "Not a diagnosis. Not a substitute for professional medical care.",
                  "created_at": datetime.now(timezone.utc)}
        result = collection("assessments").insert_one(record)
        record["_id"] = result.inserted_id
        return jsonify({"assessment": serialize(record)}), 201

    @app.get("/api/assessments")
    @token_required
    def assessments():
        docs = collection("assessments").find({"user_id": ObjectId(g.user_id)}).sort("created_at", -1).limit(30)
        return jsonify({"assessments": [serialize(d) for d in docs]})

    @app.get("/api/doctors")
    @token_required
    def doctors():
        docs = collection("users").find({"role": "doctor"}, {"name": 1, "email": 1, "specialty": 1, "bio": 1}).limit(100)
        return jsonify({"doctors": [serialize(d) for d in docs]})

    @app.post("/api/appointments")
    @token_required
    def book_appointment():
        data = request.get_json(silent=True) or {}
        doctor_id, scheduled = str(data.get("doctor_id", "")), str(data.get("scheduled_at", ""))
        if g.role != "patient":
            return jsonify({"error": "Only patient accounts can request appointments."}), 403
        if not ObjectId.is_valid(doctor_id) or not scheduled:
            return jsonify({"error": "A valid doctor_id and scheduled_at are required."}), 400
        try:
            scheduled_dt = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
            if scheduled_dt.tzinfo is None:
                return jsonify({"error": "scheduled_at must include a timezone."}), 400
            if scheduled_dt <= datetime.now(timezone.utc):
                return jsonify({"error": "Appointment time must be in the future."}), 400
        except ValueError:
            return jsonify({"error": "scheduled_at must be a valid ISO-8601 date-time."}), 400
        doctor = collection("users").find_one({"_id": ObjectId(doctor_id), "role": "doctor"})
        if not doctor:
            return jsonify({"error": "Doctor not found"}), 404
        appointment = {"patient_id": ObjectId(g.user_id), "doctor_id": ObjectId(doctor_id),
                       "scheduled_at": scheduled_dt.astimezone(timezone.utc), "status": "requested", "created_at": datetime.now(timezone.utc)}
        appointment["_id"] = collection("appointments").insert_one(appointment).inserted_id
        return jsonify({"appointment": serialize(appointment)}), 201

    @app.get("/api/appointments")
    @token_required
    def appointments():
        query = {"patient_id": ObjectId(g.user_id)} if g.role == "patient" else {"doctor_id": ObjectId(g.user_id)}
        docs = collection("appointments").find(query).sort("created_at", -1).limit(100)
        return jsonify({"appointments": [serialize(d) for d in docs]})

    @app.patch("/api/appointments/<appointment_id>")
    @token_required
    def update_appointment(appointment_id):
        if g.role != "doctor":
            return jsonify({"error": "Only clinician accounts can update appointment requests."}), 403
        if not ObjectId.is_valid(appointment_id):
            return jsonify({"error": "Invalid appointment id."}), 400
        data = request.get_json(silent=True) or {}
        status = str(data.get("status", "")).lower()
        if status not in ("accepted", "declined"):
            return jsonify({"error": "Status must be accepted or declined."}), 400
        result = collection("appointments").update_one(
            {"_id": ObjectId(appointment_id), "doctor_id": ObjectId(g.user_id), "status": "requested"},
            {"$set": {"status": status, "updated_at": datetime.now(timezone.utc)}},
        )
        if result.matched_count == 0:
            return jsonify({"error": "Appointment not found or no longer awaiting a response."}), 404
        appointment = collection("appointments").find_one({"_id": ObjectId(appointment_id)})
        return jsonify({"appointment": serialize(appointment)})

    def authorized_socket_user(token, room):
        payload = decode_access_token(token)
        if not ObjectId.is_valid(room) or db is None:
            raise jwt.InvalidTokenError("Invalid consultation room")
        appointment = collection("appointments").find_one({"_id": ObjectId(room)})
        if not appointment or str(appointment["patient_id"]) != payload.get("sub") and str(appointment["doctor_id"]) != payload.get("sub"):
            raise jwt.InvalidTokenError("Not a consultation participant")
        return payload

    @socketio.on("join_consultation")
    def join_consultation(data):
        token = (data or {}).get("token", "")
        room = str((data or {}).get("room", ""))
        try:
            authorized_socket_user(token, room)
            join_room(room)
            emit("peer_joined", {"room": room}, to=room, include_self=False)
        except jwt.InvalidTokenError:
            emit("signaling_error", {"error": "Authentication failed"})

    @socketio.on("webrtc_signal")
    def webrtc_signal(data):
        payload = data or {}
        token = payload.get("token", "")
        room = str(payload.get("room", ""))
        signal = payload.get("signal", {})
        try:
            authorized_socket_user(token, room)
            if isinstance(signal, dict) and signal.get("type") in ("offer", "answer", "ice"):
                emit("webrtc_signal", {"signal": signal}, to=room, include_self=False)
        except jwt.InvalidTokenError:
            emit("signaling_error", {"error": "Authentication failed"})

    return app
