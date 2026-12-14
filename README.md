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

## Demo clinician setup

Patient registration is intentionally the only public registration flow; users cannot grant themselves clinician privileges. To add a demo clinician, run the provisioning script from `backend/` after setting these environment variables in your local shell or a secure admin environment:

- `MONGODB_URI` — your Atlas connection string
- `MONGODB_DB` — optional, defaults to `synapse_health_ai`
- `DOCTOR_NAME`
- `DOCTOR_EMAIL`
- `DOCTOR_PASSWORD` — at least 12 characters
- `DOCTOR_SPECIALTY` — optional

Then run:

```bash
python scripts/seed_doctor.py
```

The script stores only a password hash. Do not paste database credentials into chat, commit them, or use this demo clinician workflow for real clinical services. Patients can then select a clinician, submit a future appointment request, and view its status in the app. Requests remain in `requested` state; clinician approval, scheduling availability and notifications are not implemented yet.

## Automated checks

GitHub Actions runs the backend smoke and token-expiry tests on pushes and pull requests to `main`.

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
