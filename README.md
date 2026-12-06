# StockPilot – Smart Inventory Management System

**Smart Inventory. Better Business.**

StockPilot is a web-based inventory and business management application designed to help small businesses manage their products, inventory, purchases, sales, suppliers, customers, and payments through a centralized platform.

It aims to simplify everyday business operations, improve stock visibility, and provide useful insights into business activities.

## Live Project

<https://stockpilot-web-lof7.onrender.com>

**Deployment Status: Live and Working**

## Features

### 1. Dashboard
- Business overview
- Inventory statistics
- Stock distribution
- Business activity summary

### 2. Product Management
- Add, edit, and manage products
- Unique SKU and barcode fields
- Product categorization
- Purchase and selling prices
- GST configuration
- Product descriptions

### 3. Inventory Management
- Track available stock
- Monitor low-stock products
- Record inventory transactions
- Manage opening stock
- Maintain stock movement history

### 4. Purchase Management
- Create purchase orders
- Manage suppliers
- Record purchased items
- Track purchase status
- Receive stock into inventory

### 5. Sales Management
- Record customer sales
- Manage sale items
- Track sales transactions
- Update inventory through sales transactions

### 6. Supplier Management
- Add and manage suppliers
- Store supplier contact details
- View supplier information

### 7. Customer Management
- Maintain customer records
- Manage customer details
- Associate customers with sales

### 8. Payment Management
- Record payment information
- Track payment status
- Manage payment records

### 9. Reports and Notifications
- Business reports
- Inventory insights
- Low-stock notifications
- Business activity notifications

### 10. User and Business Management
- Business registration
- User authentication
- Admin and staff roles
- Role-based permissions
- Business profile settings
- Category management

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React |
| Build Tool | Vite |
| Programming Language | JavaScript |
| Backend | Python |
| Backend Framework | FastAPI |
| Database | PostgreSQL |
| Database Platform | Supabase |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Authentication | Supabase Auth |
| Deployment | Render |
| Version Control | Git and GitHub |

## Application Architecture

StockPilot follows a frontend-backend architecture.

- **Frontend:** React provides the interactive user interface.
- **Backend:** FastAPI handles API requests and business logic.
- **Database:** PostgreSQL stores business, product, inventory, and transaction information.
- **ORM:** SQLAlchemy handles database operations.
- **Authentication:** Supabase Auth manages user authentication.
- **Deployment:** Render hosts the frontend and backend services.

## Live Application Links

| Service | URL |
|---|---|
| Frontend | https://stockpilot-web-lof7.onrender.com |
| Backend API | https://stockpilot-api-dm62.onrender.com |
| API Documentation | https://stockpilot-api-dm62.onrender.com/docs |
| Health Check | https://stockpilot-api-dm62.onrender.com/health |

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
│   │   ├── security.py
│   │   └── main.py
│   │
│   ├── requirements.txt
│   ├── .env.example
│   └── .python-version
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── lib/
│   │   └── pages/
│   │
│   ├── package.json
│   └── .env.example
│
└── README.md
```

## Installation and Setup

### Prerequisites

- Python 3.12
- Node.js and npm
- Git
- Supabase account

### 1. Clone the Repository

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

Create a `.env` file using `backend/.env.example`.

Configure the required environment variables, including:

- DATABASE_URL
- SUPABASE_URL
- SUPABASE_JWT_SECRET
- SUPABASE_SERVICE_KEY
- CORS_ORIGINS

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend address: `http://127.0.0.1:8000`

API documentation: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Create a `.env` file using `frontend/.env.example`.

Configure:

- VITE_API_URL
- VITE_SUPABASE_URL
- VITE_SUPABASE_ANON_KEY

Start the frontend:

```bash
npm run dev
```

Frontend address: `http://localhost:5173`

## Security

- Environment variables are used for sensitive configuration.
- Actual `.env` files should never be committed to GitHub.
- Database credentials and service-role keys must remain private.
- Authentication and role-based access control are used to protect business operations.

## Future Improvements

- Complete end-to-end testing of all business workflows
- Improve dashboard analytics
- Enhance inventory reporting
- Further improve mobile responsiveness
- Strengthen validation and error handling
- Optimize application performance

## Author

**Pavithra Lakshmi V**

GitHub: https://github.com/pavithralakshmiv

## Project Objective

StockPilot is developed as a practical full-stack software engineering project to explore frontend development, REST API design, database management, authentication, inventory workflows, and cloud deployment.

---

**StockPilot – Smart Inventory. Better Business.**
