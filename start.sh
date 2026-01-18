#!/bin/bash

# Startup script for Movie Match Lab Platform

echo "🎬 Starting Movie Match Lab Platform..."
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  Warning: .env file not found. Please create one with Azure OpenAI credentials."
    echo "   Example:"
    echo "   AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/"
    echo "   AZURE_OPENAI_APIKEY=your_api_key"
    echo "   AZURE_OPENAI_MODEL=gpt-5-nano"
    echo "   AZURE_OPENAI_API_VERSION=2024-12-01-preview"
    echo ""
fi

# Start backend in background
echo "🚀 Starting FastAPI backend on port 8000..."
cd /Users/keshav/Desktop/HACKATHON
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# Wait a bit for backend to start
sleep 3

# Start frontend
echo "🎨 Starting React frontend on port 8080..."
cd FRONTEND/movie-match-lab
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ Platform started!"
echo "   Backend API: http://localhost:8000"
echo "   Frontend: http://localhost:8080"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT
wait
