# Campus Connect API

Flask API backed by Supabase.

## Run locally

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Create a `.env` file with `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY`.
4. Start the development server with `python app.py`.

The local server listens on port 5000 by default. The `/` endpoint returns a
service description and can be used as a basic health check.

## Deploy on Render

This repository includes a `render.yaml` Blueprint for the web service. In
Render, create a new Blueprint deployment from this repository and set these
environment variables for the service when prompted:

- `SUPABASE_URL`
- `SUPABASE_PUBLISHABLE_KEY`

Use the Supabase publishable key intended for client access. Never commit
`.env` or a Supabase secret/service-role key. The service runs with Gunicorn and
uses Render's `PORT` environment variable.

## API routes

- `GET /api/events`
- `GET /api/events/<id>`
- `POST /api/registrations`
- `GET /api/me/registrations?user_id=<uuid>`
- `GET /api/events/<id>/registrations`
