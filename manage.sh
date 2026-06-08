#!/bin/bash

# LogAno Management Script
# Usage: ./manage.sh [start|stop|restart|status|train|populate|open|test|help]

PID_FILE="server.pid"
LOG_FILE="server.log"
PORT=8000
HOST="127.0.0.1"
URL="http://$HOST:$PORT"
DASHBOARD_URL="$URL/dashboard"

function show_help() {
    echo "LogAno Management Utility"
    echo "========================="
    echo "Usage: ./manage.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start           Start the dev server in the background"
    echo "  stop            Stop the running server"
    echo "  restart         Restart the server"
    echo "  status          Check if the server is running and print health info"
    echo "  train [file]    Train the ML model (default: data/baseline/sample_nginx_baseline.log)"
    echo "  populate [file] Send anomalies (default: inline anomalies) or upload log file"
    echo "  open            Open the glassmorphic dashboard in your default browser"
    echo "  test            Run the automated pytest suite with coverage"
    echo "  help            Show this help message"
    echo ""
    echo "Dashboard URL: $DASHBOARD_URL"
    echo ""
}

function start_server() {
    echo "Checking if server is already running..."
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "Server is already running (PID: $(cat $PID_FILE))."
        echo "Dashboard URL: $DASHBOARD_URL"
        return 0
    fi

    # Check if port is in use
    if nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Port $PORT is already in use by another process."
        echo "Dashboard URL: $DASHBOARD_URL"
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
        echo "Dashboard URL: $DASHBOARD_URL"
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
        echo "Dashboard URL: $DASHBOARD_URL"
    else
        # Try to find uvicorn process running app.main
        PID=$(pgrep -f "uvicorn app.main:app")
        if [ ! -z "$PID" ]; then
            echo "Found running server (PID: $PID). Stopping..."
            kill $PID 2>/dev/null
            echo "Server stopped."
            echo "Dashboard URL: $DASHBOARD_URL"
        else
            echo "No running server found."
        fi
    fi
}

function check_status() {
    if nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Server: RUNNING on $URL"
        echo "Dashboard URL: $DASHBOARD_URL"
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
        echo "Dashboard URL: $DASHBOARD_URL"
    fi
}

function train_model() {
    if ! nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Server is not running. Start it first using './manage.sh start'."
        return 1
    fi

    BASELINE_FILE=${1:-"data/baseline/sample_nginx_baseline.log"}
    if [ ! -f "$BASELINE_FILE" ]; then
        if [ -f "data/baseline/$BASELINE_FILE" ]; then
            BASELINE_FILE="data/baseline/$BASELINE_FILE"
        else
            echo "Error: Baseline file '$BASELINE_FILE' not found (also checked 'data/baseline/$BASELINE_FILE')."
            return 1
        fi
    fi

    echo "Training Isolation Forest model on baseline logs from '$BASELINE_FILE'..."
    python3 -c "
import urllib.request, json
try:
    with open('$BASELINE_FILE', 'r') as f:
        lines = [line.strip() for line in f if line.strip()]
    entries = [{'raw_line': line, 'format': 'nginx'} for line in lines]
    payload = {'entries': entries, 'n_estimators': 50, 'contamination': 0.05}
    req = urllib.request.Request('$URL/model/train', data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as resp:
        print('Training successful:', json.loads(resp.read().decode()))
except Exception as e:
    print('Training failed:', e)
"
    echo "Dashboard URL: $DASHBOARD_URL"
}

function populate_dashboard() {
    if ! nc -z "$HOST" "$PORT" 2>/dev/null; then
        echo "Error: Server is not running. Start it first using './manage.sh start'."
        return 1
    fi

    ANOMALIES_FILE="$1"

    if [ ! -z "$ANOMALIES_FILE" ]; then
        if [ ! -f "$ANOMALIES_FILE" ]; then
            if [ -f "data/raw/$ANOMALIES_FILE" ]; then
                ANOMALIES_FILE="data/raw/$ANOMALIES_FILE"
            elif [ -f "data/baseline/$ANOMALIES_FILE" ]; then
                ANOMALIES_FILE="data/baseline/$ANOMALIES_FILE"
            else
                echo "Error: Anomalies file '$ANOMALIES_FILE' not found (also checked 'data/raw/' and 'data/baseline/')."
                return 1
            fi
        fi
        echo "Uploading and analyzing anomalies file '$ANOMALIES_FILE'..."
        if command -v curl >/dev/null; then
            curl -X POST "$URL/ingest/file" -F "file=@$ANOMALIES_FILE"
            echo ""
        else
            python3 -c "
import urllib.request
try:
    with open('$ANOMALIES_FILE', 'rb') as f:
        file_content = f.read()
    boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
    body = (
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name=\"file\"; filename=\"$ANOMALIES_FILE\"\r\n'
        f'Content-Type: text/plain\r\n\r\n'
    ).encode('utf-8') + file_content + f'\r\n--{boundary}--\r\n'.encode('utf-8')

    req = urllib.request.Request(
        '$URL/ingest/file',
        data=body,
        headers={'Content-Type': f'multipart/form-data; boundary={boundary}'},
        method='POST'
    )
    with urllib.request.urlopen(req) as resp:
        print('Upload successful:', resp.read().decode())
except Exception as e:
    print('Upload failed:', e)
"
        fi
        echo "Dashboard URL: $DASHBOARD_URL"
        return 0
    fi

    echo "Sending anomalous log entries to ingestion endpoint..."
    python3 -c "
import urllib.request, json
anomalies = [
    {'raw_line': '192.168.1.250 - - [08/Jun/2026:23:45:00 +0000] \"POST /api/v1/auth/login HTTP/1.1\" 401 24', 'format': 'nginx'},
    {'raw_line': '192.168.1.188 - - [08/Jun/2026:01:23:45 +0000] \"GET /static/uploads/backups/db/config.yml.bak HTTP/1.1\" 404 0', 'format': 'nginx'},
    {'raw_line': '{\"timestamp\":\"2026-06-08T02:30:00Z\",\"remote_addr\":\"10.0.0.222\",\"method\":\"GET\",\"path\":\"/api/v1/downloads/report\",\"status\":200,\"bytes\":8888888,\"request_time\":5.22}', 'format': 'json'}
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
    echo "Dashboard URL: $DASHBOARD_URL"
}

function open_browser() {
    echo "Opening dashboard ($DASHBOARD_URL)..."
    echo "Dashboard URL: $DASHBOARD_URL"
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
    echo "Dashboard URL: $DASHBOARD_URL"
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
        train_model "$2"
        ;;
    populate)
        populate_dashboard "$2"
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
