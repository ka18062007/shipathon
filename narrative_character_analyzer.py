"""
Narrative Character Analyzer

This script analyzes character personalities from narrative descriptions
and integrates them with existing character profiles.
"""

import os
import json
import re
import logging
from typing import Dict, List
from dotenv import load_dotenv
import requests

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('narrative_analyzer.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Azure OpenAI Configuration
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_APIKEY = os.getenv("AZURE_OPENAI_APIKEY")
AZURE_OPENAI_MODEL = os.getenv("AZURE_OPENAI_MODEL", "gpt-5-nano")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

PERSONALITY_METRICS = [
    "humor", "logic", "optimism", "rebelliousness",
    "emotional_expression", "confidence", "verbosity", "formality"
]


class NarrativeCharacterAnalyzer:
    """Analyzes character personalities from narrative descriptions."""
    
    def __init__(self):
        """Initialize analyzer."""
        if not AZURE_OPENAI_ENDPOINT or not AZURE_OPENAI_APIKEY:
            raise ValueError("Azure OpenAI credentials not found in environment variables")
        
        self.endpoint = AZURE_OPENAI_ENDPOINT.rstrip('/')
        self.api_key = AZURE_OPENAI_APIKEY
        self.model = AZURE_OPENAI_MODEL
        self.api_version = AZURE_OPENAI_API_VERSION
    
    def parse_narrative_text(self, text: str) -> Dict[str, str]:
        """
        Parse narrative text to extract character descriptions.
        
        Args:
            text: Full narrative text
            
        Returns:
            Dictionary mapping character names to their descriptions
        """
        characters = {}
        
        # Split text by character name patterns (all caps, sometimes with quotes)
        # Pattern: CHARACTER NAME (optional alternative names)
        # Followed by descriptive text until next character name or end
        
        # Try to find character sections
        # Look for lines that are all caps (potential character headers)
        lines = text.split('\n')
        current_character = None
        current_description = []
        
        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            
            # Check if this is a character header (all caps, at least 5 chars)
            if line_stripped.isupper() and len(line_stripped) > 5:
                # Save previous character if exists
                if current_character:
                    characters[current_character] = '\n'.join(current_description)
                
                # Start new character
                current_character = line_stripped
                current_description = []
            else:
                if current_character:
                    current_description.append(line_stripped)
        
        # Save last character
        if current_character:
            characters[current_character] = '\n'.join(current_description)
        
        return characters
    
    def extract_character_sections(self, text: str) -> Dict[str, str]:
        """
        Extract character sections from narrative text.
        More robust extraction method.
        """
        characters = {}
        
        # Split text by character headers (all caps names on their own line)
        # Look for patterns like "RANCHODDAS SHAMALDAS CHANCHAD", "RAJU RASTOGI", "FARHAN QURESHI"
        
        # Method 1: Find all character headers (lines that are all caps and contain character names)
        lines = text.split('\n')
        current_character = None
        current_section = []
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # Check if this is a character header
            if line_stripped.isupper() and len(line_stripped) > 5:
                # Check if it matches known character patterns
                upper_line = line_stripped.upper()
                
                if 'RANCHODDAS' in upper_line or (current_character == None and 'RANCHO' in upper_line):
                    # Save previous character if exists
                    if current_character:
                        characters[current_character] = '\n'.join(current_section).strip()
                    # Start new section
                    current_character = 'RANCHO'
                    current_section = [line_stripped]
                    continue
                elif 'RAJU' in upper_line and 'RASTOGI' in upper_line:
                    # Save previous character if exists
                    if current_character:
                        characters[current_character] = '\n'.join(current_section).strip()
                    # Start new section
                    current_character = 'RAJU'
                    current_section = [line_stripped]
                    continue
                elif 'FARHAN' in upper_line and 'QURESHI' in upper_line:
                    # Save previous character if exists
                    if current_character:
                        characters[current_character] = '\n'.join(current_section).strip()
                    # Start new section
                    current_character = 'FARHAN'
                    current_section = [line_stripped]
                    continue
            
            # If we're in a character section, add the line
            if current_character:
                # Stop if we hit another character header (but not yet added)
                if line_stripped.isupper() and len(line_stripped) > 5:
                    # This is a new header, will be handled next iteration
                    continue
                current_section.append(line_stripped)
        
        # Save last character
        if current_character:
            characters[current_character] = '\n'.join(current_section).strip()
        
        # If method 1 didn't work, try regex-based extraction
        if not characters:
            # Use regex to find sections
            pattern = r'(RANCHODDAS SHAMALDAS CHANCHAD.*?)(?=RAJU RASTOGI|FARHAN QURESHI|$)'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                characters['RANCHO'] = match.group(1).strip()
            
            pattern = r'(RAJU RASTOGI.*?)(?=FARHAN QURESHI|$)'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                characters['RAJU'] = match.group(1).strip()
            
            pattern = r'(FARHAN QURESHI.*?)$'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                characters['FARHAN'] = match.group(1).strip()
        
        return characters
    
    def analyze_character_from_narrative(self, character_name: str, narrative_text: str) -> Dict:
        """
        Analyze character personality from narrative description using Azure OpenAI.
        
        Args:
            character_name: Name of the character
            narrative_text: Narrative description of the character
            
        Returns:
            Dictionary with personality scores and justifications
        """
        logger.info(f"Analyzing {character_name} from narrative description...")
        
        # Limit text length to avoid token limits (keep first 4000 chars)
        if len(narrative_text) > 4000:
            narrative_text = narrative_text[:4000] + "..."
        
        prompt = self._create_analysis_prompt(character_name, narrative_text)
        
        try:
            response = self._make_api_call(character_name, prompt)
            return response
        except Exception as e:
            logger.error(f"Error analyzing {character_name}: {str(e)}")
            raise
    
    def _create_analysis_prompt(self, character_name: str, narrative_text: str) -> str:
        """Create the prompt for GPT analysis."""
        prompt = f"""Analyze the personality of the character "{character_name}" based on the detailed narrative description below.

CHARACTER NARRATIVE DESCRIPTION:
{narrative_text}

Please analyze this character on the following 8 personality metrics (scale 0-10):

1. Humor/Sarcasm - How much does the character use humor, wit, or sarcasm?
2. Logic/Rationality - How logical, rational, and analytical is the character?
3. Optimism - How positive and optimistic is the character's outlook?
4. Rebelliousness - How much does the character challenge authority or norms?
5. Emotional Expression - How emotionally expressive and open is the character?
6. Confidence - How self-assured and confident is the character?
7. Verbosity - How talkative and wordy is the character (based on description)?
8. Formality - How formal or informal is the character's speech style?

Provide your response as a JSON object with this exact structure:
{{
    "personality_scores": {{
        "humor": <0-10>,
        "logic": <0-10>,
        "optimism": <0-10>,
        "rebelliousness": <0-10>,
        "emotional_expression": <0-10>,
        "confidence": <0-10>,
        "verbosity": <0-10>,
        "formality": <0-10>
    }},
    "justifications": {{
        "humor": "<explanation with specific examples from narrative>",
        "logic": "<explanation with specific examples from narrative>",
        "optimism": "<explanation with specific examples from narrative>",
        "rebelliousness": "<explanation with specific examples from narrative>",
        "emotional_expression": "<explanation with specific examples from narrative>",
        "confidence": "<explanation with specific examples from narrative>",
        "verbosity": "<explanation with specific examples from narrative>",
        "formality": "<explanation with specific examples from narrative>"
    }},
    "key_traits": ["<trait1>", "<trait2>", "<trait3>"],
    "quotes": ["<famous quote 1>", "<famous quote 2>"]
}}

Respond ONLY with valid JSON, no markdown or explanation."""
        return prompt
    
    def _make_api_call(self, character_name: str, prompt: str) -> Dict:
        """Make API call to Azure OpenAI."""
        url = f"{self.endpoint}/openai/deployments/{self.model}/chat/completions"
        params = {"api-version": self.api_version}
        
        headers = {
            "Content-Type": "application/json",
            "api-key": self.api_key
        }
        
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert at analyzing character personalities from narrative descriptions. Provide detailed, accurate personality assessments in JSON format."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        }
        
        try:
            response = requests.post(url, headers=headers, params=params, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            
            if "choices" not in result or not result["choices"]:
                raise Exception("No choices in API response")
            
            content = result["choices"][0]["message"]["content"]
            
            # Clean JSON if wrapped in markdown
            content = re.sub(r'```json\n?', '', content)
            content = re.sub(r'```\n?', '', content)
            content = content.strip()
            
            # Parse JSON
            analysis = json.loads(content)
            
            # Validate structure
            if "personality_scores" not in analysis:
                raise Exception("Missing personality_scores in response")
            
            return analysis
            
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP error: {response.status_code}"
            if response.text:
                try:
                    error_data = response.json()
                    error_msg += f" - {json.dumps(error_data)}"
                except:
                    error_msg += f" - {response.text[:200]}"
            logger.error(f"API error for {character_name}: {error_msg}")
            raise Exception(error_msg)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error for {character_name}: {str(e)}")
            logger.error(f"Response content: {content[:500]}")
            raise
        except Exception as e:
            logger.error(f"Error analyzing {character_name}: {str(e)}")
            raise
    
    def merge_profiles(self, existing_profiles: Dict, narrative_profiles: Dict) -> Dict:
        """
        Merge existing character profiles with narrative-based profiles.
        
        Args:
            existing_profiles: Existing character profiles from script analysis
            narrative_profiles: New profiles from narrative analysis
            
        Returns:
            Merged profiles with enhanced data
        """
        merged = existing_profiles.copy()
        
        for char_name, narrative_data in narrative_profiles.items():
            if char_name not in merged:
                merged[char_name] = {}
            
            # Merge personality scores (narrative takes precedence for traits)
            if "personality_scores" in narrative_data:
                if "personality_scores" not in merged[char_name]:
                    merged[char_name]["personality_scores"] = {}
                
                # Use narrative scores, but validate
                for metric in PERSONALITY_METRICS:
                    if metric in narrative_data["personality_scores"]:
                        merged[char_name]["personality_scores"][metric] = narrative_data["personality_scores"][metric]
            
            # Merge justifications (narrative takes precedence)
            if "justifications" in narrative_data:
                merged[char_name]["justifications"] = narrative_data["justifications"]
            
            # Add narrative-specific data
            if "key_traits" in narrative_data:
                merged[char_name]["key_traits"] = narrative_data["key_traits"]
            
            if "quotes" in narrative_data:
                if "quotes" not in merged[char_name]:
                    merged[char_name]["quotes"] = []
                # Add unique quotes
                existing_quotes = merged[char_name].get("quotes", [])
                for quote in narrative_data["quotes"]:
                    if quote not in existing_quotes:
                        merged[char_name]["quotes"].append(quote)
            
            # Add source metadata
            merged[char_name]["analysis_source"] = "narrative_and_script"
            merged[char_name]["has_narrative_data"] = True
        
        return merged
    
    def get_top_characters(self, profiles: Dict, top_n: int = 15) -> Dict:
        """
        Get top N characters based on dialogue count or importance.
        
        Args:
            profiles: All character profiles
            top_n: Number of top characters to return
            
        Returns:
            Dictionary with top N characters
        """
        # Score characters by dialogue count and presence of narrative data
        scored_chars = []
        
        for char_name, char_data in profiles.items():
            score = 0
            
            # Base score on dialogue count
            dialogues = char_data.get("dialogues", [])
            score += len(dialogues) * 0.5
            
            # Bonus for narrative data
            if char_data.get("has_narrative_data"):
                score += 100
            
            # Bonus for having personality scores
            if char_data.get("personality_scores"):
                score += 50
            
            scored_chars.append((char_name, score, char_data))
        
        # Sort by score (descending)
        scored_chars.sort(key=lambda x: x[1], reverse=True)
        
        # Return top N
        top_chars = {name: data for name, score, data in scored_chars[:top_n]}
        
        return top_chars


def main():
    """Main function."""
    # Read narrative text from file or use provided text
    narrative_file = "character_narratives.txt"
    
    if os.path.exists(narrative_file):
        with open(narrative_file, 'r', encoding='utf-8') as f:
            narrative_text = f.read()
    else:
        logger.warning(f"Narrative file {narrative_file} not found. Please create it with character descriptions.")
        return
    
    logger.info("=" * 60)
    logger.info("Narrative Character Analyzer")
    logger.info("=" * 60)
    
    # Initialize analyzer
    analyzer = NarrativeCharacterAnalyzer()
    
    # Extract character sections
    logger.info("Extracting character sections from narrative...")
    character_sections = analyzer.extract_character_sections(narrative_text)
    logger.info(f"Found {len(character_sections)} character sections")
    
    # Analyze each character
    narrative_profiles = {}
    for char_name, char_text in character_sections.items():
        try:
            analysis = analyzer.analyze_character_from_narrative(char_name, char_text)
            narrative_profiles[char_name] = analysis
            logger.info(f"✓ Analyzed {char_name}")
        except Exception as e:
            logger.error(f"✗ Failed to analyze {char_name}: {str(e)}")
    
    # Load existing character profiles
    existing_profiles_file = "character_profiles.json"
    existing_profiles = {}
    
    if os.path.exists(existing_profiles_file):
        logger.info(f"Loading existing profiles from {existing_profiles_file}...")
        with open(existing_profiles_file, 'r', encoding='utf-8') as f:
            existing_profiles = json.load(f)
        logger.info(f"Loaded {len(existing_profiles)} existing character profiles")
    else:
        logger.warning(f"Existing profiles file {existing_profiles_file} not found. Using only narrative profiles.")
    
    # Merge profiles
    logger.info("Merging profiles...")
    merged_profiles = analyzer.merge_profiles(existing_profiles, narrative_profiles)
    
    # Get top characters
    logger.info("Selecting top 15 characters...")
    top_characters = analyzer.get_top_characters(merged_profiles, top_n=15)
    
    # Save merged profiles
    output_file = "character_profiles_enhanced.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(merged_profiles, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved all profiles to {output_file}")
    
    # Save top characters
    top_output_file = "character_profiles_top15.json"
    with open(top_output_file, 'w', encoding='utf-8') as f:
        json.dump(top_characters, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved top 15 characters to {top_output_file}")
    
    # Summary
    logger.info("=" * 60)
    logger.info("Summary:")
    logger.info(f"Total characters analyzed: {len(narrative_profiles)}")
    logger.info(f"Total merged profiles: {len(merged_profiles)}")
    logger.info(f"Top 15 characters: {len(top_characters)}")
    logger.info(f"Output files: {output_file}, {top_output_file}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
