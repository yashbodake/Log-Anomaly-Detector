#!/bin/bash

# LogAno Management Script
# Usage: ./manage.sh [start|stop|restart|status|train|populate|open|test|help]

PID_FILE="server.pid"
LOG_FILE="server.log"
PORT=8000
HOST="127.0.0.1"
URL="http://$HOST:$PORT"

function show_help() {
    echo "LogAno Management Utility"
    echo "========================="
    echo "Usage: ./manage.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start      Start the dev server in the background"
    echo "  stop       Stop the running server"
    echo "  restart    Restart the server"
    echo "  status     Check if the server is running and print health info"
    echo "  train      Train the ML model using baseline logs"
    echo "  populate   Send anomalous sample logs to populate the dashboard"
    echo "  open       Open the glassmorphic dashboard in your default browser"
    echo "  test       Run the automated pytest suite with coverage"
    echo "  help       Show this help message"
    echo ""
}

function start_server() {
    echo "Checking if server is already running..."
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "Server is already running (PID: $(cat $PID_FILE))."
        return 0
    fi

    # Check if port is in use
    if nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Port $PORT is already in use by another process."
        return 1
    fi

    echo "Starting server on $URL..."
    # Run uvicorn in the background and pipe logs
    PYTHONPATH=. uvicorn app.main:app --host "$HOST" --port "$PORT" > "$LOG_FILE" 2>&1 &
    PID=$!
    echo $PID > "$PID_FILE"
    
    # Wait for server to start
    sleep 2
    if kill -0 $PID 2>/dev/null; then
        echo "Server started successfully (PID: $PID)."
        echo "Logs are written to $LOG_FILE."
    else
        echo "Error: Server failed to start. Check $LOG_FILE for details."
        rm -f "$PID_FILE"
        return 1
    fi
}

function stop_server() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        echo "Stopping server (PID: $PID)..."
        kill $PID 2>/dev/null
        # Wait for shutdown
        for i in {1..5}; do
            if ! kill -0 $PID 2>/dev/null; then
                break
            fi
            sleep 0.5
        done
        # Force kill if still running
        if kill -0 $PID 2>/dev/null; then
            echo "Force killing server (PID: $PID)..."
            kill -9 $PID 2>/dev/null
        fi
        rm -f "$PID_FILE"
        echo "Server stopped."
    else
        # Try to find uvicorn process running app.main
        PID=$(pgrep -f "uvicorn app.main:app")
        if [ ! -z "$PID" ]; then
            echo "Found running server (PID: $PID). Stopping..."
            kill $PID 2>/dev/null
            echo "Server stopped."
        else
            echo "No running server found."
        fi
    fi
}

function check_status() {
    if nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Server: RUNNING on $URL"
        # Print status details
        python3 -c "
import urllib.request, json
try:
    resp = urllib.request.urlopen('$URL/health')
    print('Health Details:', json.loads(resp.read().decode()))
except Exception as e:
    print('Failed to retrieve health endpoint details:', e)
"
    else
        echo "Server: STOPPED"
    fi
}

function train_model() {
    if ! nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Server is not running. Start it first using './manage.sh start'."
        return 1
    fi

    echo "Training Isolation Forest model on baseline logs..."
    python3 -c "
import urllib.request, json
try:
    with open('data/baseline/sample_nginx_baseline.log', 'r') as f:
        lines = [line.strip() for line in f if line.strip()]
    entries = [{'raw_line': line, 'format': 'nginx'} for line in lines]
    payload = {'entries': entries, 'n_estimators': 50, 'contamination': 0.05}
    req = urllib.request.Request('$URL/model/train', data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as resp:
        print('Training successful:', json.loads(resp.read().decode()))
except Exception as e:
    print('Training failed:', e)
"
}

function populate_dashboard() {
    if ! nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Server is not running. Start it first using './manage.sh start'."
        return 1
    fi

    echo "Sending anomalous log entries to ingestion endpoint..."
    python3 -c "
import urllib.request, json
anomalies = [
    {'raw_line': '10.0.0.99 - - [08/Jun/2026:03:00:00 +0000] \"POST /api/v1/admin/export/secrets HTTP/1.1\" 500 9999999', 'format': 'nginx'},
    {'raw_line': '{\"timestamp\":\"2026-06-08T04:12:45Z\",\"remote_addr\":\"192.168.1.55\",\"method\":\"PUT\",\"path\":\"/api/v1/users/admin/permissions/grant\",\"status\":200,\"bytes\":128,\"request_time\":0.85}', 'format': 'json'},
    {'raw_line': '192.168.1.99 - - [08/Jun/2026:03:15:30 +0000] \"DELETE /api/v1/items/45 HTTP/1.1\" 403 2048', 'format': 'nginx'}
]
for idx, anom in enumerate(anomalies):
    req = urllib.request.Request('$URL/ingest/line', data=json.dumps(anom).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req) as resp:
            res = json.loads(resp.read().decode())
            print(f'Anomaly {idx+1} added: Anomaly Score: {res[\"anomaly_score\"]:.3f}')
    except Exception as e:
        print(f'Failed to add anomaly {idx+1}:', e)
"
}

function open_browser() {
    DASHBOARD_URL="$URL/dashboard"
    echo "Opening dashboard ($DASHBOARD_URL)..."
    if command -v xdg-open > /dev/null; then
        xdg-open "$DASHBOARD_URL"
    elif command -v open > /dev/null; then
        open "$DASHBOARD_URL"
    else
        echo "Default browser command not found. Please navigate to: $DASHBOARD_URL"
    fi
}

function run_tests() {
    echo "Running pytest suite..."
    PYTHONPATH=. pytest --cov=app/ingest --cov=app/model --cov=app/dashboard tests/
}

# Command dispatching
case "$1" in
    start)
        start_server
        ;;
    stop)
        stop_server
        ;;
    restart)
        stop_server
        start_server
        ;;
    status)
        check_status
        ;;
    train)
        train_model
        ;;
    populate)
        populate_dashboard
        ;;
    open)
        open_browser
        ;;
    test)
        run_tests
        ;;
    help|*)
        show_help
        ;;
esac
