# LogLens

**A centralized log management and monitoring platform for developers.**

LogLens is a backend-driven application designed to help developers collect, organize, search, and monitor application logs from different services in one place.

Instead of manually inspecting scattered application logs, LogLens aims to provide a centralized system where developers can investigate errors, monitor application activity, configure alerts, and understand system behaviour.

## Key Features

### 1. Authentication and User Management
- User registration and login.
- Secure password hashing.
- JWT-based authentication.
- Access-token and refresh-token handling.
- Refresh-token revocation on logout.
- Rate limiting on authentication endpoints.

### 2. Project Management
- Create and manage individual projects.
- Generate and manage project API credentials.
- Associate logs and monitoring configurations with specific projects.
- Enforce project ownership and access control.

### 3. Log Management
- Retrieve logs belonging to a project.
- Filter logs by service and severity level.
- Filter logs using timestamp ranges.
- Paginated log retrieval.
- Search logs using message text.
- Retrieve distinct services and log levels.
- View individual log entries.
- Retrieve log statistics.

Each log supports fields such as:
- Timestamp and received timestamp.
- Service name.
- Log level.
- Message.
- Stack trace.
- Additional JSON attributes.
- Error fingerprint.

### 4. Alert Management
- Create configurable alert rules.
- Configure conditions using service, log level, and message patterns.
- Set occurrence thresholds and time windows.
- Configure cooldown periods.
- Enable or disable alert rules.
- Update and delete alert configurations.
- Maintain alert history, including matched log counts.

### 5. Error Grouping
LogLens includes a database foundation for grouping related errors using fingerprints.

The error-group model tracks:
- Error fingerprint.
- Error title.
- Occurrence count.
- First and last occurrence timestamps.
- Resolution status.
- Resolution timestamp and responsible user.

The API functionality for error grouping and resolution is under development.

### 6. Usage Analytics
Project-level usage information includes:
- Total number of logs.
- Logs grouped by severity.
- Logs grouped by service.
- First and most recent log timestamps.

Further dashboard and analytics capabilities are planned.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Authentication | JWT, bcrypt |
| Data validation | Pydantic |
| Testing | Pytest |
| Database hosting | Neon PostgreSQL |

## Backend Architecture

The backend follows a modular structure, separating API routes, database models, validation schemas, authentication dependencies, and utility functions.

```text
LogLens/
│
├── backend/
│   ├── alembic/
│   │   └── versions/
│   │
│   ├── dependencies/
│   │   └── auth.py
│   │
│   ├── routers/
│   │   ├── auth.py
│   │   ├── projects.py
│   │   ├── logs.py
│   │   └── alerts.py
│   │
│   ├── schemas/
│   │   ├── logs.py
│   │   ├── alerts.py
│   │   └── usage.py
│   │
│   ├── tests/
│   │
│   ├── utils/
│   │   ├── security.py
│   │   └── rate_limiter.py
│   │
│   ├── db.py
│   ├── models.py
│   ├── main.py
│   ├── requirements.txt
│   └── .env
│
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- PostgreSQL database
- Git

### 1. Clone the repository

```bash
git clone https://github.com/AniketBankar2004/LogLens.git
cd LogLens
```

### 2. Navigate to the backend

```bash
cd backend
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux/macOS**

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file inside the backend directory.

```env
DATABASE_URL=your_postgresql_connection_string
```

Use your own PostgreSQL connection string. Never commit credentials or secrets to GitHub.

### 6. Apply database migrations

```bash
alembic upgrade head
```

### 7. Start the development server

```bash
uvicorn main:app --reload
```

The API will be available at:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

## Running Tests

Run the backend test suite using:

```bash
python -m pytest -v
```

The current backend test suite covers authentication, project access, log search and filtering, usage analytics, and alert management.

## Project Status

| Module | Status |
|---|---|
| Authentication | Implemented |
| Project Management | Implemented |
| Log Search and Filtering | Implemented |
| Alert Management | Implemented |
| Usage Analytics | Partially implemented |
| Log Ingestion | In development |
| Error Grouping APIs | Pending |
| Advanced Dashboard Analytics | Planned |

## Roadmap

- Complete log ingestion and fingerprint generation.
- Implement automatic error grouping and aggregation.
- Build error resolution and reopening APIs.
- Expand dashboard analytics and visualizations.
- Improve monitoring and alerting capabilities.
- Add further performance and scalability improvements.

---
