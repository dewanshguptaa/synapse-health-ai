"""Provision a demo clinician account using environment variables only.

Run from backend/ with MONGODB_URI, DOCTOR_NAME, DOCTOR_EMAIL and
DOCTOR_PASSWORD set. Never commit credentials or use this demo for real care.
"""
import os
from datetime import datetime, timezone

from pymongo import MongoClient
from werkzeug.security import generate_password_hash


def main():
    required = ("MONGODB_URI", "DOCTOR_NAME", "DOCTOR_EMAIL", "DOCTOR_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise SystemExit("Missing environment variables: " + ", ".join(missing))
    password = os.environ["DOCTOR_PASSWORD"]
    if len(password) < 12:
        raise SystemExit("DOCTOR_PASSWORD must be at least 12 characters.")
    client = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000)
    db = client[os.getenv("MONGODB_DB", "synapse_health_ai")]
    email = os.environ["DOCTOR_EMAIL"].strip().lower()
    db.users.create_index("email", unique=True, name="email_unique")
    now = datetime.now(timezone.utc)
    db.users.update_one(
        {"email": email},
        {"$set": {
            "name": os.environ["DOCTOR_NAME"].strip(),
            "email": email,
            "role": "doctor",
            "specialty": os.getenv("DOCTOR_SPECIALTY", "General Practice").strip(),
            "password_hash": generate_password_hash(password),
            "updated_at": now,
        }, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    print(f"Clinician account provisioned: {email}")
    client.close()


if __name__ == "__main__":
    main()
