# Movie Match Lab - Full Platform Guide

## 🎬 Platform Overview

Complete full-stack platform for matching WhatsApp chat users to 3 Idiots movie characters using AI personality analysis.

## 📋 Quick Start

### 1. Install Dependencies

**Backend (Python)**:
```bash
cd /Users/keshav/Desktop/HACKATHON
pip install -r requirements.txt
```

**Frontend (Node.js)**:
```bash
cd FRONTEND/movie-match-lab
npm install
```

### 2. Configure Environment

Create `.env` file in the HACKATHON directory:
```
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_APIKEY=your_api_key_here
AZURE_OPENAI_MODEL=gpt-5-nano
AZURE_OPENAI_API_VERSION=2024-12-01-preview
```

### 3. Start the Platform

**Option A - Using startup script (Recommended)**:
```bash
./start_platform.sh
```

**Option B - Manual start**:

Terminal 1 (Backend):
```bash
cd /Users/keshav/Desktop/HACKATHON
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

Terminal 2 (Frontend):
```bash
cd FRONTEND/movie-match-lab
npm run dev
```

## 🌐 Access Points

- **Frontend**: http://localhost:8080
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs (Swagger UI)

## 🔌 API Endpoints

### `POST /api/upload`
Upload WhatsApp chat file for analysis.

**Request**:
- Content-Type: `multipart/form-data`
- Body: `file` (text file, .txt format)

**Response**:
```json
{
  "session_id": "uuid-string",
  "status": "processing",
  "message": "File uploaded successfully. Analysis in progress."
}
```

### `GET /api/results/{session_id}`
Get analysis results for a session.

**Response** (processing):
```json
{
  "status": "processing",
  "participants": [],
  "total_users": 0
}
```

**Response** (completed):
```json
{
  "status": "completed",
  "participants": [
    {
      "name": "Username",
      "character": {
        "id": "rancho",
        "name": "Rancho",
        "fullName": "Rancchoddas Shamaldas Chanchad",
        "color": "hsl(340, 82%, 52%)",
        "tagline": "The Genius Rebel",
        "emoji": "🎓",
        ...
      },
      "similarity_score": 92.5
    }
  ],
  "total_users": 5
}
```

### `GET /api/characters`
Get all available characters with full details.

### `GET /api/health`
Health check endpoint.

## 🔄 Workflow

1. **Upload**: User uploads WhatsApp chat export (.txt file)
2. **Processing**: Backend parses messages, analyzes personalities, matches to characters
3. **Polling**: Frontend polls `/api/results/{session_id}` every 2 seconds
4. **Display**: Results shown when status is "completed"

## 🛠️ Architecture

### Backend (`api.py`)
- FastAPI REST API
- WhatsApp parser integration
- User personality analyzer (Azure OpenAI)
- Character matcher (similarity metrics)
- Session-based result storage

### Frontend (`FRONTEND/movie-match-lab/`)
- React + TypeScript + Vite
- File upload component
- Results display with character cards
- Real-time polling for results

## 📁 Key Files

- `api.py` - FastAPI backend server
- `whatsapp_parser.py` - WhatsApp chat parser
- `user_analyzer.py` - User personality analysis
- `character_matcher.py` - Character matching logic
- `character_profiles_top15.json` - Character personality profiles
- `FRONTEND/movie-match-lab/src/pages/Index.tsx` - Upload page
- `FRONTEND/movie-match-lab/src/pages/Results.tsx` - Results page

## 🐛 Troubleshooting

1. **ModuleNotFoundError: No module named 'fastapi'**
   ```bash
   pip install fastapi uvicorn python-multipart
   ```

2. **CORS errors in browser**
   - Check that frontend port (8080) is in CORS allow_origins in `api.py`
   - Make sure backend is running on port 8000

3. **File upload fails**
   - Ensure file is `.txt` format
   - Check file size limits (may need to adjust FastAPI limits)

4. **Analysis fails**
   - Verify Azure OpenAI credentials in `.env`
   - Check API endpoint and model name are correct
   - Review backend logs for detailed errors

5. **Results not loading**
   - Check browser console for API errors
   - Verify session_id is passed correctly in URL
   - Check backend is processing the analysis

## 📊 Data Flow

```
WhatsApp Chat (.txt)
    ↓
POST /api/upload
    ↓
Backend: Parse Messages
    ↓
Backend: Analyze Users (Azure OpenAI)
    ↓
Backend: Match to Characters
    ↓
Store Results (session_id)
    ↓
GET /api/results/{session_id}
    ↓
Frontend: Display Results
```

## 🎯 Next Steps

1. Test the platform with a WhatsApp chat export
2. Review API documentation at `/docs`
3. Customize character data in `api.py` if needed
4. Adjust similarity metrics in `character_matcher.py`

## 📝 Notes

- Analysis runs asynchronously in background tasks
- Session results are stored in-memory (will be lost on restart)
- For production, use Redis or database for session storage
- Frontend polls every 2 seconds until results are ready
