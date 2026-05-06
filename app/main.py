from flask import Flask, request, jsonify, Response
import os
import time
import datetime
import random
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

# Environment variables
MODE = os.getenv("MODE", "stable")
VERSION = os.getenv("APP_VERSION", "1.0.0")
START_TIME = time.time()

# ====================== METRICS ======================
http_requests_total = Counter('http_requests_total', 'Total HTTP requests', ['method', 'path', 'status_code'])
http_request_duration = Histogram('http_request_duration_seconds', 'Request latency', ['method', 'path'])
app_uptime = Gauge('app_uptime_seconds', 'App uptime')
app_mode = Gauge('app_mode', '0=stable, 1=canary')
chaos_active = Gauge('chaos_active', '0=none, 1=slow, 2=error')

chaos_config = {"mode": None, "duration": 0, "error_rate": 0.0}

def update_gauges():
    app_uptime.set(round(time.time() - START_TIME, 2))
    app_mode.set(1 if MODE == "canary" else 0)
    chaos_active.set({"none":0, "slow":1, "error":2}.get(chaos_config["mode"], 0))

@app.before_request
def before_request():
    request.start_time = time.time()

@app.after_request
def after_request(response):
    duration = time.time() - getattr(request, 'start_time', time.time())
    http_requests_total.labels(request.method, request.path, response.status_code).inc()
    http_request_duration.labels(request.method, request.path).observe(duration)
    update_gauges()
    return response

@app.route('/metrics')
def metrics():
    update_gauges()
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

@app.route('/')
def home():
    # Handle chaos
    if chaos_config["mode"] == "slow":
        time.sleep(chaos_config["duration"])
    if chaos_config["mode"] == "error" and random.random() < chaos_config["error_rate"]:
        return jsonify({"error": "Chaos error injected"}), 500

    response = {
        "message": f"Hello from SwiftDeploy! I am in {MODE} mode",
        "version": VERSION,
        "mode": MODE,
        "timestamp": datetime.datetime.now().isoformat(),
        "uptime_seconds": round(time.time() - START_TIME, 2)
    }
    
    resp = jsonify(response)
    if MODE == "canary":
        resp.headers["X-Mode"] = "canary"
    return resp

@app.route('/healthz')
def healthz():
    return jsonify({
        "status": "healthy",
        "mode": MODE,
        "uptime_seconds": round(time.time() - START_TIME, 2)
    })

@app.route('/chaos', methods=['POST'])
def chaos():
    global chaos_config
    data = request.get_json() or {}
    
    if data.get("mode") == "slow":
        chaos_config = {"mode": "slow", "duration": int(data.get("duration", 2)), "error_rate": 0.0}
    elif data.get("mode") == "error":
        chaos_config = {"mode": "error", "duration": 0, "error_rate": float(data.get("rate", 0.5))}
    elif data.get("mode") == "recover":
        chaos_config = {"mode": None, "duration": 0, "error_rate": 0.0}
    
    return jsonify({"status": "chaos updated", "config": chaos_config})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", 3000)))
