# AI-Powered HR Support Assistant using IBM Watsonx

A full-stack, portfolio-grade enterprise HR self-service platform that enables employees to ask natural-language questions about company policies, search an indexed HR knowledge base with source citations, and seamlessly escalate unresolved issues into tracked HR support tickets.

Built with **React.js, Tailwind CSS, Flask, SQLAlchemy (SQLite)**, and a modular **IBM Watsonx AI provider layer** supporting both **IBM watsonx Assistant (v2 API)** and **IBM watsonx.ai (IBM Granite foundation models)** — plus a transparent local retrieval-grounded **MockAIProvider** so the entire application works out-of-the-box without IBM credentials.

> **Important Note on Honesty & Demo Data**
> - All preloaded policy documents are fictional **DEMO SAMPLE POLICIES** (clearly labeled `[DEMO SAMPLE POLICY]`).
> - When `AI_PROVIDER=mock` or IBM credentials are missing, the UI and API explicitly indicate **Local Demo Mode (Mock AI)** and never falsely claim to be connected to live IBM Cloud services.

---

## Table of Contents

1. [Problem Statement](#problem-statement)
2. [Project Objectives](#project-objectives)
3. [Key Features](#key-features)
4. [Technology Stack](#technology-stack)
5. [System Architecture](#system-architecture)
6. [How IBM watsonx Assistant & watsonx.ai Are Used](#how-ibm-watsonx-assistant--watsonxai-are-used)
7. [Project Folder Structure](#project-folder-structure)
8. [Demo Login Credentials](#demo-login-credentials)
9. [Installation & Startup Instructions](#installation--startup-instructions)
10. [Environment Variable Configuration](#environment-variable-configuration)
11. [IBM Watsonx Integration Setup](#ibm-watsonx-integration-setup)
12. [REST API Documentation](#rest-api-documentation)
13. [Running Automated Tests](#running-automated-tests)
14. [Screenshots](#screenshots)
15. [Known Limitations & Future Enhancements](#known-limitations--future-enhancements)

---

## Problem Statement

HR teams spend significant time answering repetitive employee questions about casual/sick leave allowances, attendance rules, payroll dates, health insurance benefits, work-from-home schedules, holidays, and employment documentation. Employees often struggle to search long PDF policy handbooks and lack a quick escalation path when an answer is missing.

## Project Objectives

- Deliver instant, accurate HR policy answers grounded strictly in uploaded company documents.
- Provide a clean enterprise dashboard for both employees and HR administrators.
- Integrate cleanly with **IBM watsonx Assistant** and **IBM watsonx.ai (Granite)** using official REST APIs.
- Automate HR support ticket creation and status tracking whenever the assistant cannot answer confidently.
- Demonstrate clean modular architecture, authentication, RBAC, document ingestion, RAG retrieval, and automated testing.

## Key Features

- **Role-Based Authentication**: JWT-secured login/registration, PBKDF2/scrypt password hashing, protected routes (`employee` vs `admin`).
- **Employee Dashboard**: Query statistics, open/resolved ticket counts, recent conversations, quick service links, and live AI provider status banner.
- **Interactive AI Chatbot**:
  - Natural-language Q&A with intent detection and follow-up context.
  - Persistent conversation history sidebar & delete/clear controls.
  - Source citations linking directly to the matched KB policy document.
  - Typing indicator, suggested starter prompts, and one-click **Escalate to HR Support Ticket** workflow.
- **HR Knowledge Base & RAG Document Processing**:
  - Upload **PDF** and **TXT** documents (Admin role, validated file type & size).
  - Automatic text extraction (`pypdf` for PDFs) and overlapping paragraph chunking.
  - TF-IDF vector search with cosine similarity + lexical boost for fast local retrieval.
  - Search bar, category filters, document detail viewer modal, and deletion with confirmation.
- **HR Support Ticket Automation**:
  - Unique ticket ID generation (`HR-YYYYMMDD-XXXXX`).
  - Categories (`Leave`, `Payroll`, `Attendance`, `Benefits`, `Technical Support`, `Other`) and priorities (`Low`, `Medium`, `High`, `Urgent`).
  - Full audit trail status history (`Open`, `In Progress`, `Resolved`, `Closed`).
- **Admin Console**:
  - Organization-wide KPIs (employees, conversations, total/pending/resolved tickets).
  - Interactive charts powered by Recharts (Tickets by Category, Status Distribution).
  - Quick ticket triage & direct access to Knowledge Base management.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, Vite, Tailwind CSS, React Router, Axios, Lucide Icons, Recharts |
| **Backend** | Python 3.12, Flask, Flask-CORS, REST APIs |
| **Database** | SQLite, SQLAlchemy, Flask-SQLAlchemy |
| **AI & Retrieval** | IBM watsonx Assistant v2 API, IBM watsonx.ai ML v1 (Granite), `requests`, `scikit-learn` TF-IDF cosine retrieval, `pypdf` |
| **Auth & Security** | PyJWT, Werkzeug password hashing, python-dotenv, RBAC decorators |
| **Testing** | pytest, unittest.mock |

## System Architecture

```mermaid
flowchart LR
    U[Employee / Admin] --> FE[React + Tailwind Frontend]
    FE -->|Axios + Bearer JWT| API[Flask REST API]
    API --> AUTH[JWT Auth & RBAC]
    API --> DOC[Document Processor<br/>PDF / TXT Chunking]
    API --> RET[TF-IDF Vector Retriever]
    API --> CHAT[Chat Service]
    API --> TKT[Ticket Automation Service]
    DOC --> DB[(SQLite + SQLAlchemy)]
    RET --> DB
    TKT --> DB
    CHAT --> RET
    CHAT --> PF[AI Provider Factory]
    PF -->|AI_PROVIDER=mock| MOCK[MockAIProvider<br/>Local KB Grounding]
    PF -->|AI_PROVIDER=watsonx_assistant| WA[IBM watsonx Assistant v2<br/>REST API]
    PF -->|AI_PROVIDER=watsonx_ai| WAI[IBM watsonx.ai ML v1<br/>Granite Model + IAM Token]
```

## How IBM watsonx Assistant & watsonx.ai Are Used

The AI layer is abstracted behind `backend/src/ai/base_provider.py` (`AIProvider`) so providers can be switched purely via environment variables:

1. **`WatsonxAssistantProvider` (`watsonx_assistant`)**
   - Manages per-conversation sessions using `POST /v2/assistants/{assistant_id}/sessions?version=2024-08-25`.
   - Sends user messages to `POST /v2/assistants/{assistant_id}/sessions/{session_id}/message?version=2024-08-25`.
   - Automatically recreates expired sessions (`404`) and cleans up sessions on conversation deletion (`DELETE .../sessions/{session_id}`).
   - Authenticates via HTTP Basic Auth (`apikey` + `WATSONX_ASSISTANT_API_KEY`).

2. **`WatsonxAIProvider` (`watsonx_ai`)**
   - Exchanges `WATSONX_AI_API_KEY` for an IBM Cloud IAM bearer token at `POST https://iam.cloud.ibm.com/identity/token`.
   - Caches the IAM token in memory with automatic refresh before expiration (and single retry on `401`).
   - Sends grounded RAG prompts (containing retrieved HR KB excerpts + recent conversation history) to `POST {WATSONX_AI_URL}/ml/v1/text/generation?version=2025-02-11` using an IBM Granite model (default `ibm/granite-3-3-8b-instruct`).

3. **`MockAIProvider` (`mock`)**
   - Runs completely locally with zero external API keys.
   - Detects HR intent, extracts the most relevant sentences from retrieved policy chunks, attaches source references, and offers ticket escalation when retrieval confidence is low.
   - Explicitly flags every response with `is_mock: true`.

## Project Folder Structure

```text
AI-POWERED HR SUPPORT ASSISTANT/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── app.py
│   ├── config.py
│   ├── run.py
│   ├── requirements.txt
│   ├── sample_docs/
│   │   ├── demo_leave_and_attendance_policy.txt
│   │   ├── demo_payroll_and_benefits_guide.txt
│   │   ├── demo_wfh_and_company_rules.txt
│   │   ├── demo_holidays_and_onboarding_handbook.txt
│   │   └── demo_hr_policy_summary.pdf
│   ├── uploads/
│   ├── src/
│   │   ├── database.py
│   │   ├── seed_data.py
│   │   ├── models/          # user, conversation, document, ticket
│   │   ├── auth/            # jwt_handler, decorators
│   │   ├── ai/              # base, mock, watsonx_assistant, watsonx_ai, factory
│   │   ├── services/        # document_processor, retrieval, chat, ticket
│   │   ├── controllers/     # auth, chat, document, ticket, dashboard
│   │   ├── routes/          # Flask blueprints
│   │   └── utils/           # validators, errors
│   └── tests/               # pytest suite
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── context/         # AuthContext, ToastContext
        ├── services/        # api.js (Axios client)
        ├── components/      # Layout, modals, badges, banners, cards
        └── pages/           # Login, Dashboard, Chatbot, KB, Tickets, Admin
```

## Demo Login Credentials

The backend automatically seeds these fictional accounts on first startup:

| Role | Email | Password | Access Level |
| --- | --- | --- | --- |
| **Employee** | `employee@demo.company.com` | `Employee@123` | Dashboard, Chatbot, KB read/search, own tickets |
| **HR Admin** | `admin@demo.company.com` | `Admin@123` | Full access + Upload/Delete KB docs, Admin Console, all tickets |

## Installation & Startup Instructions

### Prerequisites
- Python 3.10+ (tested on Python 3.12)
- Node.js 18+ and npm (tested on Node 20)

### 1. Environment Configuration
```bash
cp .env.example .env
```
*(Leave `AI_PROVIDER=mock` to run locally without IBM credentials.)*

### 2. Backend Setup (Flask)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python run.py
```
The API server starts at `http://127.0.0.1:5000`. Check health at `http://127.0.0.1:5000/api/health`.

### 3. Frontend Setup (React + Vite)
In a new terminal:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api` requests automatically to `http://127.0.0.1:5000`.

## Environment Variable Configuration

Key variables in `.env` (see [.env.example](.env.example) for the complete reference):

- `SECRET_KEY` / `JWT_SECRET_KEY`: Strong random secrets for signing JWT tokens.
- `CORS_ORIGINS`: Comma-separated allowed frontend origins.
- `DATABASE_URL`: SQLite URI (defaults to `backend/instance/hr_assistant.db`).
- `AI_PROVIDER`: `mock`, `watsonx_assistant`, or `watsonx_ai`.
- `AI_FALLBACK_TO_MOCK`: When `true`, transparently falls back to `MockAIProvider` if live credentials are missing or unreachable.
- `SEED_DEMO_DATA`: Seeds demo accounts, sample policies, and sample tickets when `true`.

## IBM Watsonx Integration Setup

### Option A: Enable IBM watsonx Assistant
1. Create a **watsonx Assistant** instance in IBM Cloud.
2. Open **Service Credentials** and copy your **API Key** and **Service URL** (including `/instances/{instance_id}`).
3. Open your Assistant **Settings -> Assistant Details** and copy the **Assistant ID** (environment/live ID).
4. Set in `.env`:
   ```env
   AI_PROVIDER=watsonx_assistant
   WATSONX_ASSISTANT_API_KEY=<your-api-key>
   WATSONX_ASSISTANT_URL=https://api.<region>.assistant.watson.cloud.ibm.com/instances/<instance-id>
   WATSONX_ASSISTANT_ID=<your-assistant-id>
   WATSONX_ASSISTANT_VERSION=2024-08-25
   ```

### Option B: Enable IBM watsonx.ai (Granite Models)
1. Provision **watsonx.ai** in IBM Cloud and create a project.
2. Create an **IBM Cloud IAM API Key** (`Manage -> Access (IAM) -> API keys`).
3. Copy your **Project ID** from the project's **Manage -> General** page.
4. Set in `.env`:
   ```env
   AI_PROVIDER=watsonx_ai
   WATSONX_AI_API_KEY=<your-iam-api-key>
   WATSONX_AI_URL=https://<region>.ml.cloud.ibm.com
   WATSONX_AI_PROJECT_ID=<your-project-id>
   WATSONX_AI_VERSION=2025-02-11
   WATSONX_AI_MODEL_ID=ibm/granite-3-3-8b-instruct
   ```
5. Restart the Flask backend. The status pill in the top bar will update to show **Live IBM Watsonx**.

## REST API Documentation

Full JSON endpoint directory is also served at `GET /api/docs`.

| Group | Method | Endpoint | Auth | Description |
| --- | --- | --- | --- | --- |
| Auth | `POST` | `/api/auth/register` | Public | Register a new employee account |
| Auth | `POST` | `/api/auth/login` | Public | Authenticate and receive JWT token |
| Auth | `GET` | `/api/auth/profile` | JWT | Fetch authenticated user profile |
| Chat | `POST` | `/api/chat/message` | JWT | Send HR question, run RAG + AI provider |
| Chat | `GET` | `/api/chat/history` | JWT | List user conversations & messages |
| Chat | `GET` | `/api/chat/history/:id` | JWT | Get a specific conversation |
| Chat | `DELETE` | `/api/chat/history` | JWT | Clear all conversations for user |
| Chat | `DELETE` | `/api/chat/history/:id` | JWT | Delete a specific conversation |
| Docs | `POST` | `/api/documents/upload` | Admin | Upload & index PDF/TXT document |
| Docs | `GET` | `/api/documents` | JWT | List/search/filter HR policy documents |
| Docs | `GET` | `/api/documents/:id` | JWT | View full extracted text & metadata |
| Docs | `DELETE` | `/api/documents/:id` | Admin | Delete document and its indexed chunks |
| Tickets | `POST` | `/api/tickets` | JWT | Create a new HR support ticket |
| Tickets | `GET` | `/api/tickets` | JWT | List own tickets (or all for Admin) |
| Tickets | `GET` | `/api/tickets/:id` | JWT | View ticket details & status history |
| Tickets | `PUT` | `/api/tickets/:id/status` | Admin | Update ticket status with audit note |
| Stats | `GET` | `/api/dashboard/stats` | JWT | Employee stats (+ Admin metrics if admin) |
| System | `GET` | `/api/health` | Public | API health & AI provider connectivity |
| System | `GET` | `/api/docs` | Public | JSON summary of API endpoints |

## Running Automated Tests

```bash
cd backend
pytest -v
```

Tests run against an isolated in-memory SQLite database and cover authentication, RBAC, document uploads (TXT & PDF), retrieval-grounded chatbot Q&A, escalation fallbacks, ticket lifecycle, and mocked unit tests for IBM watsonx Assistant and watsonx.ai IAM token caching.

## Screenshots

*(Add screenshots after running the app locally and capturing your favorite views.)*
- `screenshots/login.png` — Enterprise Login & Demo Quick-Fill
- `screenshots/dashboard.png` — Employee HR Dashboard
- `screenshots/chatbot.png` — AI Chatbot with Source Citations & Ticket Escalation
- `screenshots/knowledge-base.png` — HR Knowledge Base & PDF Upload
- `screenshots/tickets.png` — Support Ticket Tracking & History Timeline
- `screenshots/admin.png` — Admin Analytics Console

## Known Limitations & Future Enhancements

- **Vector Search Engine**: Currently uses lightweight `scikit-learn` TF-IDF cosine similarity for portability without heavy C++ dependencies. Production deployments can plug in **ChromaDB**, **FAISS**, or **IBM watsonx.data / Milvus** with dense neural embeddings (`ibm/slate-125m-english-rtrvr`).
- **IBM Live Verification**: Live IBM watsonx Assistant and watsonx.ai calls require valid IBM Cloud credentials; unit tests verify request/response schemas and token refresh logic with mocked HTTP responses.
- **Future Enhancements**:
  - Email / Slack / Microsoft Teams notifications for ticket status changes.
  - Multi-language HR support and voice-to-text chat input.
  - SSO / OAuth2 enterprise identity provider integration (IBM Security Verify / Azure AD).
  - Real-time document streaming previews and automated policy version diffing.
#   A I - P O W E R E D - H R - S U P P O R T - A S S I S T A N T  
 