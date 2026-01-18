# Movie Match Lab - Platform Startup Guide

## Overview
This platform matches WhatsApp chat users to 3 Idiots movie characters based on personality analysis using Azure OpenAI.

## Architecture

### Backend (FastAPI)
- **Port**: 8000
- **Location**: `/Users/keshav/Desktop/HACKATHON/api.py`
- **Features**:
  - Upload WhatsApp chat files (.txt)
  - Parse and analyze user messages
  - Match users to characters using similarity metrics
  - RESTful API with session-based results

### Frontend (React + TypeScript + Vite)
- **Port**: 8080
- **Location**: `/Users/keshav/Desktop/HACKATHON/FRONTEND/movie-match-lab/`
- **Features**:
  - Beautiful UI for chat upload
  - Real-time results display
  - Character matching visualization

## Prerequisites

1. **Python Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Node.js Dependencies** (in frontend directory):
   ```bash
   cd FRONTEND/movie-match-lab
   npm install
   ```

3. **Environment Variables** (`.env` file):
   ```
   AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
   AZURE_OPENAI_APIKEY=your_api_key
   AZURE_OPENAI_MODEL=gpt-5-nano
   AZURE_OPENAI_API_VERSION=2024-12-01-preview
   ```

## Starting the Platform

### Option 1: Using the Startup Script (Recommended)
```bash
./start.sh
```

This will start both backend and frontend automatically.

### Option 2: Manual Start

**Terminal 1 - Backend**:
```bash
cd /Users/keshav/Desktop/HACKATHON
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 - Frontend**:
```bash
cd /Users/keshav/Desktop/HACKATHON/FRONTEND/movie-match-lab
npm run dev
```

## API Endpoints

### `POST /api/upload`
Upload a WhatsApp chat file (.txt).

**Request**: Multipart form data with `file` field
**Response**:
```json
{
  "session_id": "uuid",
  "status": "processing",
  "message": "File uploaded successfully. Analysis in progress."
}
```

### `GET /api/results/{session_id}`
Get analysis results for a session.

**Response**:
```json
{
  "status": "completed",
  "participants": [
    {
      "name": "Username",
      "character": { ... },
      "similarity_score": 92.5
    }
  ],
  "total_users": 5
}
```

### `GET /api/characters`
Get all available characters with details.

### `GET /api/health`
Health check endpoint.

## Frontend API Integration

The frontend is configured to use `http://localhost:8000` as the API base URL by default. You can override this by setting the `VITE_API_URL` environment variable in the frontend.

## Workflow

1. User uploads WhatsApp chat file (.txt) on homepage
2. File is sent to `/api/upload`
3. Backend processes file in background:
   - Parses WhatsApp messages
   - Analyzes each user's personality
   - Matches users to characters
4. Frontend polls `/api/results/{session_id}` every 2 seconds
5. When status is "completed", results are displayed

## Troubleshooting

1. **CORS errors**: Make sure frontend port (8080) is in CORS allow_origins in `api.py`
2. **API connection errors**: Check that backend is running on port 8000
3. **File upload fails**: Ensure file is `.txt` format
4. **Analysis fails**: Check Azure OpenAI credentials in `.env`

## Development

- Backend hot-reload: Enabled with `--reload` flag
- Frontend hot-reload: Enabled by default in Vite dev mode
- API docs: http://localhost:8000/docs (Swagger UI)
