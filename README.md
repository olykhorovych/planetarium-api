# Planetarium API Service

A RESTful API service for managing planetarium astronomy shows, dome seating, show sessions, and online ticket reservations.

---

## Features

- **Custom User & Email Authentication:** Email-based registration, profile management (`/api/user/me/`), and JWT authentication (`access`, `refresh`, `verify`).
- **Role-Based Permissions:** Authenticated users have read-only access to shows, themes, domes, and sessions; staff/admin users can create and manage catalog entities.
- **Astronomy Show Image Upload:** Upload and serve images for astronomy shows via a dedicated `upload-image/` endpoint (`Pillow` + `media/`).
- **Show Sessions & Availability:** Automatic `tickets_available` calculation and reserved seat tracking per dome.
- **Ticket Reservations:** Atomic transactional booking with row/seat bounds validation and unique seat constraints per show session; users can view only their own reservations.
- **Filtering & Pagination:** Filter shows by `title` and `show_themes`, filter sessions by `date` and `astronomy_show`, with paginated session and reservation lists.
- **Rate Limiting:** DRF throttling (`10/minute` for anonymous requests, `30/minute` for authenticated users).
- **Interactive API Documentation:** Auto-generated OpenAPI 3.0 schema, Swagger UI, and ReDoc via `drf-spectacular`.
- **Dockerized Environment:** Ready-to-run `Dockerfile` and `docker-compose.yaml` with PostgreSQL and `wait_for_db`.

---

## Tech Stack

- **Python** 3.15
- **Django** 6.1.2
- **Django REST Framework** 3.18.3
- **SimpleJWT** 5.5.1
- **drf-spectacular** 0.30.0
- **PostgreSQL** 17 (Alpine) & **psycopg** 3.3.10
- **Pillow** 13.0.0
- **Docker** & **Docker Compose**

---

## Database Schema

![Database Schema](db_schema.png)

---

## Getting Started (Docker — Recommended)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/olykhorovych/planetarium-api.git
   cd planetarium-api
   ```

2. **Create `.env` from the sample template:**
   ```bash
   cp .env.sample .env
   ```
   Update the values in `.env` if needed (`SECRET_KEY`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, etc.).

3. **Build and run the containers:**
   ```bash
   docker compose up --build
   ```
   The web service will wait for PostgreSQL (`wait_for_db`), apply database migrations automatically, and start the server at `http://127.0.0.1:8000/`.

4. **Create an admin (staff) user:**
   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

5. **(Optional) Populate the database with sample data:**
   ```bash
   docker compose exec web python manage.py populate_db
   ```
   This creates sample themes, domes, shows, sessions, reservations, and two demo accounts (`admin@planetarium.local` / `admin12345` and `visitor@planetarium.local` / `visitor12345`).

6. **Run the test suite:**
   ```bash
   docker compose exec web python manage.py test
   ```

---

## Running Locally (Without Docker)

Ensure you have a running PostgreSQL instance matching the credentials in your `.env` file:

1. **Set up a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.sample .env
   ```
   Set `POSTGRES_HOST=localhost` (or your PostgreSQL host) in `.env`.

3. **Apply migrations, optionally populate sample data, and run the development server:**
   ```bash
   python manage.py migrate
   python manage.py populate_db  # optional sample data
   python manage.py runserver
   ```

---

## Environment Variables (`.env.sample`)

| Variable | Description | Example |
| --- | --- | --- |
| `SECRET_KEY` | Django secret key | `django-insecure-secret-key` |
| `DEBUG` | Debug mode (`1` enabled, `0` disabled) | `1` |
| `DJANGO_ALLOWED_HOSTS` | Space-separated allowed hosts | `localhost 127.0.0.1 [::1]` |
| `POSTGRES_DB` | PostgreSQL database name | `planetarium_db` |
| `POSTGRES_USER` | PostgreSQL username | `planetarium_user` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `postgres_password` |
| `POSTGRES_HOST` | Database host (`db` in Docker) | `db` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |

---

## Getting Access (Authentication)

Most Planetarium endpoints require authentication. Regular authenticated users have read-only access to catalog endpoints and can create/view their own reservations, while catalog write operations (and image uploads) require a staff/admin account (`createsuperuser`).

1. **Register a new user:**
   ```bash
   curl -X POST http://127.0.0.1:8000/api/user/register/ \
     -H "Content-Type: application/json" \
     -d '{"email": "visitor@example.com", "password": "strongpassword"}'
   ```
   Response (`201 Created`):
   ```json
   {
     "id": 1,
     "email": "visitor@example.com",
     "is_staff": false
   }
   ```

2. **Obtain a JWT token pair (`access` and `refresh`):**
   ```bash
   curl -X POST http://127.0.0.1:8000/api/user/token/ \
     -H "Content-Type: application/json" \
     -d '{"email": "visitor@example.com", "password": "strongpassword"}'
   ```
   Response (`200 OK`):
   ```json
   {
     "refresh": "<refresh_token>",
     "access": "<access_token>"
   }
   ```

3. **Authorize your requests:**
   - **curl / Postman:** add the header `Authorization: Bearer <access_token>`:
     ```bash
     curl http://127.0.0.1:8000/api/user/me/ \
       -H "Authorization: Bearer <access_token>"
     ```
   - **Swagger UI:** open `http://127.0.0.1:8000/api/schema/swagger-ui/`, click **Authorize**, paste your `<access_token>` into the **jwtAuth** field, and click **Authorize**.

4. **Refresh an expired access token:**
   Access tokens expire after 60 minutes; refresh tokens are valid for 7 days.
   ```bash
   curl -X POST http://127.0.0.1:8000/api/user/token/refresh/ \
     -H "Content-Type: application/json" \
     -d '{"refresh": "<refresh_token>"}'
   ```

5. **Get admin access (for creating shows, themes, domes, sessions, and uploading images):**
   Create a superuser (`docker compose exec web python manage.py createsuperuser`), then obtain a JWT token pair via `POST /api/user/token/` using the admin credentials.

---

## Main API Endpoints

### Documentation & Admin
- `GET /api/schema/` — OpenAPI 3.0 schema
- `GET /api/schema/swagger-ui/` — Swagger UI
- `GET /api/schema/redoc/` — ReDoc UI
- `GET /admin/` — Django Admin panel

### User & Auth (`/api/user/`)
- `POST /api/user/register/` — Register a new user
- `POST /api/user/token/` — Obtain JWT access & refresh tokens
- `POST /api/user/token/refresh/` — Refresh access token
- `POST /api/user/token/verify/` — Verify token validity
- `GET / PUT / PATCH /api/user/me/` — Retrieve or update current user profile

### Planetarium (`/api/planetarium/`)
- `GET / POST /api/planetarium/show_themes/` — List or create show themes
- `GET / POST /api/planetarium/planetarium_domes/` — List or create planetarium domes
- `GET / POST /api/planetarium/astronomy_shows/` — List (filterable by `?title=`, `?show_themes=`) or create astronomy shows
- `GET /api/planetarium/astronomy_shows/{id}/` — Retrieve astronomy show details
- `POST /api/planetarium/astronomy_shows/{id}/upload-image/` — Upload an image for an astronomy show (staff only)
- `GET / POST /api/planetarium/show_sessions/` — List (filterable by `?date=YYYY-MM-DD`, `?astronomy_show=`) or create show sessions
- `GET / PUT / PATCH / DELETE /api/planetarium/show_sessions/{id}/` — Retrieve, update, or delete a show session
- `GET / POST /api/planetarium/reservations/` — List current user's reservations or book tickets
