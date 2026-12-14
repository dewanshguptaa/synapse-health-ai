# Synapse Health AI

A full-stack educational telehealth starter built with Next.js, Flask, MongoDB Atlas, JWT authentication and Socket.IO signaling.

> **Clinical safety:** This project is not a medical device and does not diagnose, treat, or replace a licensed clinician. The symptom assessment is a conservative educational triage aid. It must not be used for emergencies. Never enter real patient data into an unreviewed deployment.

## Structure
- `frontend/` — Next.js App Router interface
- `backend/` — Flask REST API, MongoDB persistence, JWT auth and Socket.IO signaling

## Local development

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

### Frontend
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Frontend: http://localhost:3000 — API: http://localhost:5000

## Required configuration
Set a strong `JWT_SECRET`, `MONGODB_URI`, and `MONGODB_DB` in `backend/.env`. Set `NEXT_PUBLIC_API_URL` in `frontend/.env.local`. For production, configure CORS to the exact frontend origin and use HTTPS/WSS.

## Video calls
The API provides authenticated Socket.IO signaling rooms for offer/answer/ICE exchange. WebRTC media is peer-to-peer; production deployments need STUN/TURN infrastructure. Configure a TURN server for reliable connectivity. Never expose TURN credentials in source control; use short-lived credentials issued by a backend.

## AI integration
The symptom endpoint uses conservative keyword-based safety routing and does not claim diagnostic accuracy. Any future model integration requires clinical validation, medical oversight, privacy review, and jurisdiction-specific regulatory assessment before real-world use.

## Security checklist before production
- Use managed secrets; never commit `.env` files.
- Add email verification, password reset, rate limiting, audit logs and account lockout.
- Add clinician credential verification and consent workflows.
- Use a compliant hosting/database arrangement for applicable health-data laws (including India's DPDP Act where relevant).
- Complete penetration testing, privacy impact assessment and clinical safety review.
- Configure a TURN server, HTTPS/WSS, backups, retention and deletion policies.
