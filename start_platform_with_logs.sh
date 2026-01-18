#!/bin/bash

# Startup script for Movie Match Lab Platform with visible logs

echo "🎬 Starting Movie Match Lab Platform with Live Logs..."
echo ""

# Check Python and Node.js
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3."
    exit 1
fi

if ! command -v npm &> /dev/null; then
    echo "❌ npm not found. Please install Node.js."
    exit 1
fi

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  Warning: .env file not found."
    echo "   Creating a template .env file..."
    cat > .env << EOF
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_APIKEY=your_api_key_here
AZURE_OPENAI_MODEL=gpt-5-nano
AZURE_OPENAI_API_VERSION=2024-12-01-preview
EOF
    echo "   Please edit .env with your Azure OpenAI credentials."
    echo ""
fi

# Install Python dependencies if needed
echo "📦 Checking Python dependencies..."
pip install -q fastapi uvicorn python-multipart || {
    echo "❌ Failed to install Python dependencies"
    exit 1
}

# Check if frontend node_modules exists
if [ ! -d "FRONTEND/movie-match-lab/node_modules" ]; then
    echo "📦 Installing frontend dependencies (this may take a while)..."
    cd FRONTEND/movie-match-lab
    npm install
    cd ../..
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🚀 Starting backend with live logs..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check if port 8000 is already in use
if lsof -ti:8000 > /dev/null 2>&1; then
    echo "⚠️  Port 8000 is already in use. Stopping existing processes..."
    lsof -ti:8000 | xargs kill -9 2>/dev/null || true
    sleep 2
fi

cd /Users/keshav/Desktop/HACKATHON

# Create named pipes for logging (better for background processes)
BACKEND_LOG_PIPE=/tmp/backend_log_pipe_$$
FRONTEND_LOG_PIPE=/tmp/frontend_log_pipe_$$

mkfifo "$BACKEND_LOG_PIPE" 2>/dev/null || true
mkfifo "$FRONTEND_LOG_PIPE" 2>/dev/null || true

# Function to display logs with prefix
show_backend_logs() {
    while IFS= read -r line; do
        echo "[BACKEND] $line" | tee -a backend.log
    done < "$BACKEND_LOG_PIPE"
}

show_frontend_logs() {
    while IFS= read -r line; do
        echo "[FRONTEND] $line" | tee -a frontend.log
    done < "$FRONTEND_LOG_PIPE"
}

# Start log viewers in background
show_backend_logs &
BACKEND_LOG_VIEWER=$!

show_frontend_logs &
FRONTEND_LOG_VIEWER=$!

# Start backend
python3 -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload --log-level info > "$BACKEND_LOG_PIPE" 2>&1 &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Check if backend started successfully
if ! ps -p $BACKEND_PID > /dev/null; then
    echo "❌ Backend failed to start. Check backend.log for details."
    kill $BACKEND_LOG_VIEWER $FRONTEND_LOG_VIEWER 2>/dev/null
    rm -f "$BACKEND_LOG_PIPE" "$FRONTEND_LOG_PIPE"
    exit 1
fi

echo ""
echo "🎨 Starting frontend with live logs..."
echo ""

# Start frontend
cd FRONTEND/movie-match-lab
npm run dev > "$FRONTEND_LOG_PIPE" 2>&1 &
FRONTEND_PID=$!

# Wait a bit for frontend to start
sleep 2

echo ""
echo "✅ Platform started successfully!"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "   🎬 Frontend:    http://localhost:8080"
echo "   🔧 Backend API: http://localhost:8000"
echo "   📚 API Docs:    http://localhost:8000/docs"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📋 Logs are displayed below (also saved to backend.log and frontend.log)"
echo "Press Ctrl+C to stop both servers"
echo ""

# Cleanup function
cleanup() {
    echo ""
    echo "🛑 Stopping servers..."
    kill $BACKEND_PID $FRONTEND_PID $BACKEND_LOG_VIEWER $FRONTEND_LOG_VIEWER 2>/dev/null
    rm -f "$BACKEND_LOG_PIPE" "$FRONTEND_LOG_PIPE"
    exit
}

trap cleanup INT TERM

# Wait for processes
wait