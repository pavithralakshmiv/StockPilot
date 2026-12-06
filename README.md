# StockPilot – Smart Inventory Management System

**Smart Inventory. Better Business.**

StockPilot is a web-based inventory and business management application designed to help small businesses manage their products, stock, suppliers, customers, purchases, sales, and payments from one place.

The project is currently under development. Features, integrations, and deployment are being tested and improved.

## Project Status

🚧 **In Progress**

The core application and backend API have been developed. Frontend integration, deployment configuration, testing, and further improvements are ongoing.

## Key Features

- **Business Management** – Business registration and business profile management.
- **Authentication** – User authentication and session management.
- **Role-Based Access** – Admin and staff permissions.
- **Product Management** – Manage products, categories, and product details.
- **Inventory Management** – Track stock levels and inventory transactions.
- **Supplier Management** – Maintain supplier information.
- **Customer Management** – Maintain customer records.
- **Purchase Management** – Create and manage purchase orders.
- **Sales Management** – Record and manage sales.
- **Payment Management** – Track payment information.
- **Dashboard and Reports** – View business and inventory information.
- **Notifications** – Display relevant business notifications.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Database Platform | Supabase |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Authentication | Supabase Auth |
| Deployment | Render |
| Version Control | Git and GitHub |

## Project Architecture

The application follows a frontend-backend architecture.

1. The React frontend provides the user interface.
2. The FastAPI backend handles business logic and API requests.
3. SQLAlchemy manages database operations.
4. PostgreSQL stores application data.
5. Supabase provides database and authentication services.

## Live Deployment

- **Frontend:** https://stockpilot-web-lof7.onrender.com
- **Backend API:** https://stockpilot-api-rizj.onrender.com
- **API Documentation:** https://stockpilot-api-rizj.onrender.com/docs

*Deployment and frontend-backend connectivity are still being tested.*

## Local Setup

### Prerequisites

- Python 3.12
- Node.js and npm
- Git
- Supabase project

### 1. Clone the repository

```bash
git clone https://github.com/pavithralakshmiv/StockPilot.git
cd StockPilot
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file inside the backend folder and configure the required database and Supabase environment variables using the provided `.env.example`.

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend runs locally at:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Create a `.env` file using the frontend `.env.example` and configure the required frontend environment variables.

Start the frontend:

```bash
npm run dev
```

Frontend runs locally at:

`http://localhost:5173`

## Project Structure

```text
StockPilot/
│
├── backend/
│   ├── app/
│   │   ├── routers/
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── database.py
│   │   ├── config.py
│   │   ├── deps.py
│   │   └── main.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── lib/
│   │   └── pages/
│   ├── package.json
│   └── .env.example
│
└── README.md
```

## Current Development Focus

- Completing frontend and backend integration.
- Resolving deployment and CORS configuration.
- Testing authentication and business registration.
- Verifying inventory and transaction workflows.
- Improving application reliability and user experience.

## Future Improvements

- Complete end-to-end testing.
- Improve dashboard and reporting features.
- Enhance inventory analytics.
- Improve mobile responsiveness.
- Further strengthen security and error handling.

## Author

**Pavithra Lakshmi V**


GitHub: https://github.com/pavithralakshmiv

---

*StockPilot is an ongoing project developed to explore practical software engineering concepts, API development, database management, authentication, and full-stack application development.*
