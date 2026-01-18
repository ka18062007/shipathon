#!/bin/bash

# Startup script for Movie Match Lab Platform

echo "🎬 Starting Movie Match Lab Platform..."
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
echo "🚀 Starting backend on port 8000..."

# Check if port 8000 is already in use
if lsof -ti:8000 > /dev/null 2>&1; then
    echo "⚠️  Port 8000 is already in use. Stopping existing processes..."
    lsof -ti:8000 | xargs kill -9 2>/dev/null || true
    sleep 2
fi

cd /Users/keshav/Desktop/HACKATHON

# Start backend with logs visible in terminal AND saved to file
python3 -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload --log-level info 2>&1 | tee backend.log &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Check if backend started successfully
if ! ps -p $BACKEND_PID > /dev/null; then
    echo "❌ Backend failed to start. Check backend.log for details."
    exit 1
fi

echo "🎨 Starting frontend on port 8080..."
cd FRONTEND/movie-match-lab
npm run dev 2>&1 | tee ../../frontend.log &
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
echo "Press Ctrl+C to stop both servers"
echo ""

# Wait for Ctrl+C
trap "echo ''; echo '🛑 Stopping servers...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT
wait
