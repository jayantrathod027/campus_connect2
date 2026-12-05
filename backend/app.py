import os
from uuid import UUID

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from postgrest import APIError
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)
# These endpoints are intentionally public and may be called from any browser origin.
# Implement CORS directly so the app does not need an extra package.
@app.after_request
def add_cors_headers(response):
    if request.path.startswith("/api/"):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response

supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
if not supabase_url or not supabase_key:
    raise RuntimeError("Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in backend/.env")

supabase: Client = create_client(supabase_url, supabase_key)


def valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def api_error(error):
    # PostgREST errors can include query details; return a short client-safe message.
    return jsonify({"error": getattr(error, "message", "Database request failed")}), 400


@app.get("/")
def index():
    return jsonify({"service": "Campus Connect API", "endpoints": [
        "GET /api/events", "GET /api/events/<id>",
        "POST /api/registrations", "GET /api/me/registrations",
        "GET /api/events/<id>/registrations",
    ]})


@app.get("/api/events")
def list_events():
    query = supabase.table("events").select("*")
    status = request.args.get("status")
    if status:
        query = query.eq("status", status)
    try:
        result = query.execute()
        return jsonify(result.data), 200
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>")
def get_event(event_id):
    event_id = valid_uuid(event_id)
    if not event_id:
        return jsonify({"error": "Invalid event id"}), 400
    try:
        result = supabase.table("events").select("*").eq("id", event_id).maybe_single().execute()
        if not result.data:
            return jsonify({"error": "Event not found"}), 404
        return jsonify(result.data), 200
    except APIError as error:
        return api_error(error)


@app.post("/api/registrations")
def create_registration():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    user_id = valid_uuid(body.get("user_id"))
    event_id = valid_uuid(body.get("event_id"))
    if not user_id or not event_id:
        return jsonify({"error": "Valid user_id and event_id are required"}), 400
    try:
        # Distinguish duplicate registration from missing event/user or other DB errors.
        existing = (supabase.table("registrations").select("id")
                    .eq("user_id", user_id).eq("event_id", event_id).limit(1).execute())
        if existing.data:
            return jsonify({"error": "User is already registered for this event"}), 409

        event_result = (supabase.table("events").select("id, capacity, status")
                        .eq("id", event_id).maybe_single().execute())
        if not event_result.data:
            return jsonify({"error": "Event not found"}), 404
        event = event_result.data
        if event.get("status") and event["status"].lower() not in ("open", "published", "active"):
            return jsonify({"error": "Event is not open for registration"}), 409
        user_result = supabase.table("users").select("id").eq("id", user_id).maybe_single().execute()
        if not user_result.data:
            return jsonify({"error": "User not found"}), 404
        capacity = event.get("capacity")
        if capacity is not None:
            count_result = (supabase.table("registrations").select("id", count="exact")
                            .eq("event_id", event_id).execute())
            if (count_result.count or 0) >= capacity:
                return jsonify({"error": "Event is full"}), 409
        result = (supabase.table("registrations")
                  .insert({"user_id": user_id, "event_id": event_id})
                  .execute())
        return jsonify(result.data[0] if result.data else {}), 201
    except APIError as error:
        # Handle a concurrent duplicate insert when the DB has its unique constraint.
        if getattr(error, "code", None) == "23505":
            return jsonify({"error": "User is already registered for this event"}), 409
        return api_error(error)


@app.get("/api/me/registrations")
def my_registrations():
    user_id = valid_uuid(request.args.get("user_id"))
    if not user_id:
        return jsonify({"error": "Provide a valid user_id query parameter"}), 400
    try:
        result = (supabase.table("registrations")
                  .select("*, events(*)").eq("user_id", user_id).execute())
        return jsonify(result.data), 200
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>/registrations")
def event_registrations(event_id):
    event_id = valid_uuid(event_id)
    if not event_id:
        return jsonify({"error": "Invalid event id"}), 400
    try:
        event_result = (supabase.table("events").select("id")
                        .eq("id", event_id).maybe_single().execute())
        if not event_result.data:
            return jsonify({"error": "Event not found"}), 404
        result = (supabase.table("registrations")
                  .select("*, users(id, email, role)").eq("event_id", event_id).execute())
        return jsonify(result.data), 200
    except APIError as error:
        return api_error(error)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
