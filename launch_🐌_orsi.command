#!/bin/bash

# Launch Orsi

cd "/Users/kugel/AI-File-Steward" || exit 1

source .venv/bin/activate

# Start the backend in the background.
uvicorn orsi.backend.app:app \
    --host 127.0.0.1 \
    --port 8000 &

SERVER_PID=$!

# Wait briefly for the server to start.
sleep 2

# Open the browser.
open "http://127.0.0.1:8000"

# Keep this Terminal window alive until the server exits.
wait $SERVER_PID