import os
import time
import random
import threading
from datetime import datetime, timezone
from flask import Flask, jsonify, request, g

# ─────────────────────────────────────────
# SETUP
# ─────────────────────────────────────────

app = Flask(__name__)

# Read environment variables injected by Docker
# os.getenv("VAR", "default") means: use VAR if it exists, else use "default"
MODE        = os.getenv("MODE", "stable")       # "stable" or "canary"
APP_VERSION = os.getenv("APP_VERSION", "1.0.0") # version string
APP_PORT    = int(os.getenv("APP_PORT", "3000")) # port number

# Record the exact second this server started
# We use this to calculate uptime on /healthz
START_TIME = time.time()

# ─────────────────────────────────────────
# CHAOS STATE
# Think of this as a "chaos settings box"
# It starts empty (no chaos), and POST /chaos fills it
# ─────────────────────────────────────────
chaos_state = {
    "mode": None,        # None | "slow" | "error" | "recover"
    "duration": 0,       # seconds to sleep (for "slow" mode)
    "error_rate": 0.0,   # 0.0 to 1.0 (for "error" mode)
}

# A lock ensures two requests don't edit chaos_state at the same time
# Think of it like a "one person in the room at a time" sign
chaos_lock = threading.Lock()


# ─────────────────────────────────────────
# BEFORE EVERY REQUEST
# This runs automatically before any endpoint
# ─────────────────────────────────────────
@app.before_request
def apply_chaos():
    """Apply chaos effects BEFORE the actual endpoint runs."""
    # Only apply chaos in canary mode
    if MODE != "canary":
        return

    with chaos_lock:
        current_chaos = chaos_state["mode"]
        duration      = chaos_state["duration"]
        error_rate    = chaos_state["error_rate"]

    if current_chaos == "slow":
        # Sleep N seconds before responding — simulates a slow server
        time.sleep(duration)

    elif current_chaos == "error":
        # Randomly return 500 errors based on error_rate
        # random.random() gives a number between 0.0 and 1.0
        # If error_rate is 0.5, roughly half of requests will fail
        if random.random() < error_rate:
            return jsonify({"error": "Chaos error injected"}), 500


# ─────────────────────────────────────────
# AFTER EVERY RESPONSE
# Adds the X-Mode header to canary responses
# ─────────────────────────────────────────
@app.after_request
def add_headers(response):
    """Add X-Mode header if we're in canary mode."""
    if MODE == "canary":
        response.headers["X-Mode"] = "canary"
    return response


# ─────────────────────────────────────────
# ENDPOINT 1: GET /
# Welcome message
# ─────────────────────────────────────────
@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "message": f"Welcome! Running in {MODE} mode.",
        "mode":    MODE,
        "version": APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }), 200


# ─────────────────────────────────────────
# ENDPOINT 2: GET /healthz
# Liveness check — is the server healthy?
# ─────────────────────────────────────────
@app.route("/healthz", methods=["GET"])
def healthz():
    # time.time() gives current seconds since epoch
    # Subtracting START_TIME gives us uptime in seconds
    uptime_seconds = round(time.time() - START_TIME, 2)

    return jsonify({
        "status": "ok",
        "uptime_seconds": uptime_seconds,
    }), 200


# ─────────────────────────────────────────
# ENDPOINT 3: POST /chaos
# Only works in canary mode
# ─────────────────────────────────────────
@app.route("/chaos", methods=["POST"])
def chaos():
    # Block access in stable mode entirely
    if MODE != "canary":
        return jsonify({"error": "Chaos endpoint only available in canary mode"}), 403

    body = request.get_json()

    # Validate: body must exist and have a "mode" field
    if not body or "mode" not in body:
        return jsonify({"error": "Request body must include 'mode'"}), 400

    requested_mode = body["mode"]

    with chaos_lock:
        if requested_mode == "slow":
            # Example body: { "mode": "slow", "duration": 5 }
            chaos_state["mode"]     = "slow"
            chaos_state["duration"] = body.get("duration", 2)
            chaos_state["error_rate"] = 0.0
            msg = f"Chaos mode set to SLOW for {chaos_state['duration']}s"

        elif requested_mode == "error":
            # Example body: { "mode": "error", "rate": 0.5 }
            chaos_state["mode"]       = "error"
            chaos_state["error_rate"] = body.get("rate", 0.5)
            chaos_state["duration"]   = 0
            msg = f"Chaos mode set to ERROR at rate {chaos_state['error_rate']}"

        elif requested_mode == "recover":
            # Reset everything back to normal
            chaos_state["mode"]       = None
            chaos_state["duration"]   = 0
            chaos_state["error_rate"] = 0.0
            msg = "Chaos cleared. Service recovering."

        else:
            return jsonify({"error": f"Unknown chaos mode: {requested_mode}"}), 400

    return jsonify({"status": "ok", "message": msg}), 200


# ─────────────────────────────────────────
# START THE SERVER
# ─────────────────────────────────────────
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=APP_PORT)
