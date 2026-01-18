"""
FastAPI Backend for Movie Match Lab

This API serves the frontend with endpoints for:
- Uploading WhatsApp chat files
- Analyzing user personalities
- Matching users to movie characters
- Retrieving results and character data
"""

import os
import json
import uuid
import logging
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Import our existing modules
from whatsapp_parser import WhatsAppParser
from user_analyzer import UserAnalyzer
from character_matcher import CharacterMatcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Movie Match Lab API",
    description="Backend API for matching WhatsApp chat users to 3 Idiots movie characters",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:8080", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for session results (in production, use Redis or database)
session_results: Dict[str, Dict] = {}

# Pydantic models
class CharacterResponse(BaseModel):
    id: str
    name: str
    fullName: str
    color: str
    colorSecondary: str
    tagline: str
    description: str
    traits: List[Dict[str, Any]]
    quotes: List[str]
    strengths: List[str]
    catchphrase: str
    emoji: str

class ParticipantResult(BaseModel):
    name: str
    character: CharacterResponse
    similarity_score: float

class AnalysisResponse(BaseModel):
    session_id: str
    status: str
    participants: List[ParticipantResult]
    total_users: int


# Character mapping from backend character names to frontend character IDs
CHARACTER_MAP = {
    "RANCHO": "rancho",
    "FARHAN": "farhan",
    "RAJU": "raju",
    "PIA": "pia",
    "VIRUS": "virus",
    "DIRECTOR": "virus",
    "CHATUR": "chatur",
    "JOY": "joy",
    "JOY LOBO": "joy",
    "MILLIMETER": "mms",
    "MM": "mms",
}

# Load character data from frontend structure
def load_character_data() -> Dict[str, CharacterResponse]:
    """Load character data and return as dictionary indexed by ID."""
    # Default character data structure
    characters_data = {
        "rancho": CharacterResponse(
            id="rancho",
            name="Rancho",
            fullName="Rancchoddas Shamaldas Chanchad",
            color="hsl(340, 82%, 52%)",
            colorSecondary="hsl(340, 82%, 70%)",
            tagline="The Genius Rebel",
            description="You're a free-spirited innovator who believes learning should be about passion, not grades.",
            traits=[
                {"name": "Creativity", "percentage": 95, "color": "hsl(340, 82%, 52%)"},
                {"name": "Leadership", "percentage": 88, "color": "hsl(207, 90%, 54%)"},
                {"name": "Empathy", "percentage": 92, "color": "hsl(88, 100%, 51%)"},
            ],
            quotes=["Follow excellence, success will chase you!", "All is well!"],
            strengths=["Problem Solver", "Innovator", "Natural Leader"],
            catchphrase="Aal Izz Well!",
            emoji="🎓"
        ),
        "farhan": CharacterResponse(
            id="farhan",
            name="Farhan",
            fullName="Farhan Qureshi",
            color="hsl(207, 90%, 54%)",
            colorSecondary="hsl(207, 90%, 70%)",
            tagline="The Passionate Artist",
            description="You're someone who dreams big but often feels pulled between expectations and passion.",
            traits=[
                {"name": "Creativity", "percentage": 90, "color": "hsl(340, 82%, 52%)"},
                {"name": "Loyalty", "percentage": 95, "color": "hsl(207, 90%, 54%)"},
                {"name": "Sensitivity", "percentage": 88, "color": "hsl(88, 100%, 51%)"},
            ],
            quotes=["I was born to be a wildlife photographer!", "Follow your heart!"],
            strengths=["Artistic Eye", "Loyal Friend", "Storyteller"],
            catchphrase="Follow your heart!",
            emoji="📷"
        ),
        "raju": CharacterResponse(
            id="raju",
            name="Raju",
            fullName="Raju Rastogi",
            color="hsl(54, 100%, 62%)",
            colorSecondary="hsl(54, 100%, 75%)",
            tagline="The Anxious Believer",
            description="You carry the weight of expectations on your shoulders but have a heart of gold.",
            traits=[
                {"name": "Loyalty", "percentage": 98, "color": "hsl(340, 82%, 52%)"},
                {"name": "Honesty", "percentage": 95, "color": "hsl(207, 90%, 54%)"},
                {"name": "Bravery", "percentage": 88, "color": "hsl(54, 100%, 62%)"},
            ],
            quotes=["One day I will not be scared!", "Jai Bajrang Bali!"],
            strengths=["Unwavering Loyalty", "Honest to a Fault", "Family-Oriented"],
            catchphrase="Jai Bajrang Bali!",
            emoji="🙏"
        ),
        "pia": CharacterResponse(
            id="pia",
            name="Pia",
            fullName="Pia Sahastrabuddhe",
            color="hsl(88, 100%, 51%)",
            colorSecondary="hsl(88, 100%, 70%)",
            tagline="The Compassionate Rebel",
            description="You're intelligent, independent, and unafraid to stand up against injustice.",
            traits=[
                {"name": "Intelligence", "percentage": 92, "color": "hsl(340, 82%, 52%)"},
                {"name": "Compassion", "percentage": 95, "color": "hsl(207, 90%, 54%)"},
                {"name": "Courage", "percentage": 88, "color": "hsl(54, 100%, 62%)"},
            ],
            quotes=["I won't marry someone I don't love!", "Love conquers all!"],
            strengths=["Strong-Willed", "Caring Heart", "Independent Thinker"],
            catchphrase="Love conquers all!",
            emoji="💚"
        ),
        "virus": CharacterResponse(
            id="virus",
            name="Virus",
            fullName="Viru Sahastrabuddhe",
            color="hsl(291, 64%, 42%)",
            colorSecondary="hsl(291, 64%, 60%)",
            tagline="The Perfectionist",
            description="You believe in excellence through discipline and hard work.",
            traits=[
                {"name": "Discipline", "percentage": 98, "color": "hsl(340, 82%, 52%)"},
                {"name": "Knowledge", "percentage": 95, "color": "hsl(207, 90%, 54%)"},
                {"name": "Strictness", "percentage": 92, "color": "hsl(88, 100%, 51%)"},
            ],
            quotes=["Life is a race. If you don't run fast, you'll be trampled!", "Excellence is not a skill, it's an attitude!"],
            strengths=["Disciplined", "Knowledgeable", "High Standards"],
            catchphrase="Life is a race!",
            emoji="🎖️"
        ),
        "chatur": CharacterResponse(
            id="chatur",
            name="Chatur",
            fullName="Chatur Ramalingam (Silencer)",
            color="hsl(36, 100%, 50%)",
            colorSecondary="hsl(36, 100%, 65%)",
            tagline="The Ambitious Competitor",
            description="You're driven by success and competition. You work incredibly hard.",
            traits=[
                {"name": "Ambition", "percentage": 98, "color": "hsl(340, 82%, 52%)"},
                {"name": "Hard Work", "percentage": 95, "color": "hsl(207, 90%, 54%)"},
                {"name": "Competition", "percentage": 92, "color": "hsl(88, 100%, 51%)"},
            ],
            quotes=["I will beat you one day!", "Chamatkaar!"],
            strengths=["Incredibly Hardworking", "Never Gives Up", "Goal-Oriented"],
            catchphrase="Chamatkaar!",
            emoji="📚"
        ),
        "joy": CharacterResponse(
            id="joy",
            name="Joy Lobo",
            fullName="Joy Lobo",
            color="hsl(4, 90%, 58%)",
            colorSecondary="hsl(4, 90%, 70%)",
            tagline="The Tragic Dreamer",
            description="You're a brilliant mind crushed by a system that doesn't understand you.",
            traits=[
                {"name": "Innovation", "percentage": 95, "color": "hsl(340, 82%, 52%)"},
                {"name": "Creativity", "percentage": 92, "color": "hsl(207, 90%, 54%)"},
                {"name": "Passion", "percentage": 88, "color": "hsl(54, 100%, 62%)"},
            ],
            quotes=["My invention could change the world!", "Dream big!"],
            strengths=["Brilliant Inventor", "Creative Thinker", "Passionate"],
            catchphrase="Dream big!",
            emoji="💡"
        ),
        "mms": CharacterResponse(
            id="mms",
            name="MM",
            fullName="Millimeter (MM)",
            color="hsl(187, 100%, 42%)",
            colorSecondary="hsl(187, 100%, 60%)",
            tagline="The Loyal Sidekick",
            description="You're always there for your friends, even when things get tough.",
            traits=[
                {"name": "Loyalty", "percentage": 96, "color": "hsl(340, 82%, 52%)"},
                {"name": "Friendship", "percentage": 94, "color": "hsl(207, 90%, 54%)"},
                {"name": "Reliability", "percentage": 92, "color": "hsl(54, 100%, 62%)"},
            ],
            quotes=["Friends forever!", "Friendship first!"],
            strengths=["Always Reliable", "Great Friend", "Humble"],
            catchphrase="Friendship first!",
            emoji="🤝"
        ),
    }
    return characters_data


def map_character_name(backend_name: str) -> str:
    """Map backend character name to frontend character ID."""
    name_upper = backend_name.upper()
    return CHARACTER_MAP.get(name_upper, "rancho")  # Default to rancho if not found


async def analyze_chat_file(session_id: str, file_path: str):
    """Background task to analyze uploaded chat file."""
    try:
        logger.info(f"Starting analysis for session {session_id}")
        logger.info(f"File path: {file_path}")
        
        # Verify file exists and is readable
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Uploaded file not found: {file_path}")
        
        if not os.access(file_path, os.R_OK):
            raise PermissionError(f"Cannot read uploaded file: {file_path}")
        
        file_size = os.path.getsize(file_path)
        logger.info(f"File size: {file_size} bytes")
        
        # Stage 1: Parse WhatsApp chat
        session_results[session_id].update({
            "progress": {
                "stage": "parsing",
                "message": "Parsing WhatsApp chat file...",
                "current": 0,
                "total": 0,
                "percentage": 10
            }
        })
        
        parser = WhatsAppParser(file_path)
        messages = parser.parse_file()
        
        if not messages or len(messages) == 0:
            raise ValueError("No messages found in the uploaded file. Please check the file format.")
        
        logger.info(f"Successfully parsed {len(messages)} messages")
        
        raw_user_data = parser.aggregate_user_messages()
        
        if not raw_user_data or len(raw_user_data) == 0:
            raise ValueError("No users found in the chat file.")
        
        cleaned_user_data = parser.clean_user_messages(raw_user_data)
        
        total_users = len(cleaned_user_data)
        logger.info(f"Parsed {total_users} users from chat")
        
        # Stage 2: Analyze users
        session_results[session_id].update({
            "progress": {
                "stage": "analyzing",
                "message": f"Analyzing personalities for {total_users} users...",
                "current": 0,
                "total": total_users,
                "percentage": 30
            }
        })
        
        analyzer = UserAnalyzer()
        user_profiles = {}
        analyzed_count = 0
        
        for username, data in cleaned_user_data.items():
            try:
                messages_list = data.get('messages', [])
                if messages_list:
                    # Update progress
                    analyzed_count += 1
                    session_results[session_id].update({
                        "progress": {
                            "stage": "analyzing",
                            "message": f"Analyzing {username} ({analyzed_count}/{total_users})...",
                            "current": analyzed_count,
                            "total": total_users,
                            "percentage": 30 + int((analyzed_count / total_users) * 40)
                        }
                    })
                    
                    analysis = analyzer.analyze_user(username, messages_list)
                    user_profiles[username] = {
                        "message_count": data.get('total_count', 0),
                        "personality_scores": analysis.get("personality_scores", {}),
                        "justifications": analysis.get("justifications", {}),
                    }
                    logger.info(f"Analyzed user: {username} ({analyzed_count}/{total_users})")
            except Exception as e:
                logger.error(f"Error analyzing user {username}: {str(e)}")
        
        # Stage 3: Load character profiles
        session_results[session_id].update({
            "progress": {
                "stage": "matching",
                "message": "Loading character profiles...",
                "current": 0,
                "total": len(user_profiles),
                "percentage": 75
            }
        })
        
        character_profiles_file = "character_profiles_top15.json"
        if not os.path.exists(character_profiles_file):
            character_profiles_file = "character_profiles_enhanced.json"
        
        if os.path.exists(character_profiles_file):
            with open(character_profiles_file, 'r', encoding='utf-8') as f:
                character_profiles = json.load(f)
        else:
            logger.warning("Character profiles file not found, using empty dict")
            character_profiles = {}
        
        # Stage 4: Match users to characters
        matcher = CharacterMatcher()
        participants = []
        characters_data = load_character_data()
        matched_count = 0
        
        for username, user_data in user_profiles.items():
            best_match = None
            best_score = 0
            
            if user_data.get("personality_scores"):
                # Find best matching character
                for char_name, char_data in character_profiles.items():
                    if char_data.get("personality_scores"):
                        user_vector = matcher.extract_personality_vector(user_data)
                        char_vector = matcher.extract_personality_vector(char_data)
                        
                        # Use cosine similarity
                        similarity = matcher.cosine_similarity_score(user_vector, char_vector)
                        
                        if similarity > best_score:
                            best_score = similarity
                            best_match = char_name
                
                # Map to frontend character ID
                character_id = map_character_name(best_match) if best_match else "rancho"
                character = characters_data.get(character_id, characters_data["rancho"])
                
                participants.append({
                    "name": username,
                    "character": character.dict(),
                    "similarity_score": round(best_score * 100, 1)  # Convert to percentage
                })
                
                # Update progress
                matched_count += 1
                session_results[session_id].update({
                    "progress": {
                        "stage": "matching",
                        "message": f"Matching users to characters ({matched_count}/{len(user_profiles)})...",
                        "current": matched_count,
                        "total": len(user_profiles),
                        "percentage": 75 + int((matched_count / len(user_profiles)) * 20)
                    }
                })
        
        # Store results
        session_results[session_id] = {
            "status": "completed",
            "participants": participants,
            "total_users": len(participants),
            "progress": {
                "stage": "completed",
                "message": "Analysis complete!",
                "current": len(participants),
                "total": len(participants),
                "percentage": 100
            },
            "created_at": datetime.now().isoformat()
        }
        
        logger.info(f"Analysis completed for session {session_id}: {len(participants)} participants matched")
        
        # Clean up temporary file after successful analysis
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
        except Exception as cleanup_error:
            logger.warning(f"Failed to clean up temp file {file_path}: {cleanup_error}")
        
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        logger.error(f"Error in analysis task for session {session_id}: {str(e)}")
        logger.error(f"Traceback: {error_traceback}")
        
        # Clean up temporary file on error
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
        except:
            pass
        
        session_results[session_id] = {
            "status": "error",
            "error": str(e),
            "traceback": error_traceback,
            "created_at": datetime.now().isoformat()
        }


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/api/characters")
async def get_characters():
    """Get all available characters."""
    characters_data = load_character_data()
    return {"characters": [char.dict() for char in characters_data.values()]}


@app.post("/api/upload")
async def upload_chat(file: UploadFile = File(...), background_tasks: BackgroundTasks = BackgroundTasks()):
    """Upload WhatsApp chat file and start analysis."""
    if not file.filename.endswith('.txt'):
        raise HTTPException(status_code=400, detail="File must be a .txt file")
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.txt') as tmp_file:
        content = await file.read()
        tmp_file.write(content)
        tmp_file_path = tmp_file.name
    
    # Initialize session status with progress
    session_results[session_id] = {
        "status": "processing",
        "participants": [],
        "total_users": 0,
        "progress": {
            "stage": "uploading",
            "message": "File uploaded, starting analysis...",
            "current": 0,
            "total": 0,
            "percentage": 0
        },
        "created_at": datetime.now().isoformat()
    }
    
    # Start background analysis
    background_tasks.add_task(analyze_chat_file, session_id, tmp_file_path)
    
    return {
        "session_id": session_id,
        "status": "processing",
        "message": "File uploaded successfully. Analysis in progress."
    }


@app.get("/api/results/{session_id}")
async def get_results(session_id: str):
    """Get analysis results for a session."""
    if session_id not in session_results:
        raise HTTPException(status_code=404, detail="Session not found")
    
    result = session_results[session_id]
    
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result.get("error", "Analysis failed"))
    
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
