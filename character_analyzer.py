"""
Character Analyzer Script

This script analyzes movie script characters by:
1. Parsing script files to extract character dialogues
2. Using Azure OpenAI GPT API to analyze personality traits
3. Generating detailed personality profiles with scores and justifications
"""

import os
import json
import logging
import re
import requests
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ScriptParser:
    """Parses movie script files to extract character dialogues."""
    
    def __init__(self, script_path: str):
        self.script_path = script_path
        self.characters = defaultdict(list)
        
    def parse_script(self) -> Dict[str, List[Dict[str, str]]]:
        """
        Parse the script file to extract character dialogues with context.
        
        Returns:
            Dictionary mapping character names to their dialogues with context
        """
        try:
            with open(self.script_path, 'r', encoding='utf-8') as file:
                lines = file.readlines()
            
            logger.info(f"Successfully read {len(lines)} lines from {self.script_path}")
            
            current_character = None
            current_dialogue = []
            context_lines = []
            
            for i, line in enumerate(lines):
                line_stripped = line.strip()
                
                # Skip empty lines
                if not line_stripped:
                    if current_dialogue:
                        # End of dialogue block
                        self._add_dialogue(current_character, current_dialogue, context_lines)
                        current_dialogue = []
                        context_lines = []
                    continue
                
                # Check if line is a character name (usually uppercase, on its own line)
                # Common patterns: "CHARACTER NAME", "CHARACTER:", etc.
                if self._is_character_name(line_stripped, lines, i):
                    # Save previous dialogue if exists
                    if current_dialogue and current_character:
                        self._add_dialogue(current_character, current_dialogue, context_lines)
                    
                    # Extract character name
                    current_character = self._extract_character_name(line_stripped)
                    current_dialogue = []
                    context_lines = lines[max(0, i-3):i]  # Get 3 lines before as context
                    logger.debug(f"Found character: {current_character}")
                    
                # If we have a character, this line is likely dialogue
                elif current_character and not line_stripped.startswith(('(', '[', '{')):
                    # Skip parentheticals and stage directions for dialogue extraction
                    if line_stripped.startswith(('(', '[', '{')):
                        # Store as context/metadata
                        context_lines.append(line_stripped)
                    else:
                        current_dialogue.append(line_stripped)
            
            # Don't forget the last dialogue
            if current_dialogue and current_character:
                self._add_dialogue(current_character, current_dialogue, context_lines)
            
            logger.info(f"Extracted dialogues for {len(self.characters)} characters")
            return dict(self.characters)
            
        except FileNotFoundError:
            logger.error(f"Script file not found: {self.script_path}")
            raise
        except Exception as e:
            logger.error(f"Error parsing script: {str(e)}")
            raise
    
    def _is_character_name(self, line: str, all_lines: List[str], index: int) -> bool:
        """
        Determine if a line represents a character name.
        
        Character names are typically:
        - All uppercase or title case
        - On their own line
        - Followed by dialogue or parentheticals
        - NOT scene headers (INT., EXT., etc.)
        """
        line_stripped = line.strip()
        
        # Skip scene headers and directions
        scene_markers = [
            r'^(INT\.|EXT\.)',  # Scene headers
            r'^(FADE IN|FADE OUT|CUT TO|MONTAGE|FLASHBACK|FLASH)',  # Transitions
            r'^SCENE\s+\d+',  # Scene numbers
            r'^(MOMENTS LATER|LATER|CONTINUOUS|DAY|NIGHT)',  # Time indicators
        ]
        
        for marker in scene_markers:
            if re.match(marker, line_stripped, re.IGNORECASE):
                return False
        
        # Skip lines that are too long (likely descriptions)
        if len(line_stripped) > 60:
            return False
        
        # Common script formats
        if ':' in line:
            name_part = line.split(':')[0].strip()
            # Skip if it looks like a time/place marker
            if re.match(r'.*(–|—|-)\s*(DAY|NIGHT|MORNING|EVENING)', name_part, re.IGNORECASE):
                return False
            # Check if it's uppercase or title case
            if name_part.isupper() or (name_part.istitle() and len(name_part) < 50):
                # Ensure it's not a common script element
                if not any(word in name_part.upper() for word in ['V.O.', 'O.S.', 'CONTINUOUS', 'LATER', 'CUT']):
                    # Next line should be dialogue or parenthetical
                    if index + 1 < len(all_lines):
                        next_line = all_lines[index + 1].strip()
                        return bool(next_line) and not next_line.isupper()
        
        # Alternative: all uppercase line (without colon) - but exclude scene markers
        if line_stripped.isupper() and 3 <= len(line_stripped) <= 50:
            # Exclude scene markers and common script elements
            if not any(word in line_stripped for word in ['INT.', 'EXT.', 'FADE', 'CUT', 'SCENE', 'MONTAGE']):
                # Check if next line looks like dialogue
                if index + 1 < len(all_lines):
                    next_line = all_lines[index + 1].strip()
                    return bool(next_line) and not next_line.isupper()
        
        return False
    
    def _extract_character_name(self, line: str) -> str:
        """Extract character name from a line."""
        # Remove colon and parentheticals
        name = line.split(':')[0].strip()
        name = re.sub(r'\s*\(.*\)\s*', '', name)  # Remove parentheticals
        name = name.upper()  # Normalize to uppercase
        return name
    
    def _add_dialogue(self, character: str, dialogue_lines: List[str], context: List[str]):
        """Add dialogue entry for a character."""
        dialogue_text = ' '.join(dialogue_lines)
        context_text = ' '.join([line.strip() for line in context if line.strip()])
        
        self.characters[character].append({
            'dialogue': dialogue_text,
            'context': context_text
        })


class CharacterAnalyzer:
    """Analyzes character personalities using Azure OpenAI GPT API."""
    
    PERSONALITY_METRICS = [
        "humor",
        "logic",
        "optimism",
        "rebelliousness",
        "emotional_expression",
        "confidence",
        "verbosity",
        "formality"
    ]
    
    def __init__(self, endpoint: Optional[str] = None, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize Azure OpenAI client.
        
        Args:
            endpoint: Azure OpenAI endpoint URL
            api_key: Azure OpenAI API key
            model: Model deployment name (e.g., 'gpt-5-nano')
        """
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_key = api_key or os.getenv("AZURE_OPENAI_APIKEY")
        self.model = model or os.getenv("AZURE_OPENAI_MODEL", "gpt-5-nano")
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
        
        if not self.endpoint or not self.api_key:
            raise ValueError("Azure OpenAI endpoint and API key must be provided via environment variables or constructor")
    
    def _sanitize_dialogue(self, text: str) -> str:
        """
        Sanitize dialogue text to reduce content filter triggers.
        Removes or replaces potentially problematic phrases while preserving meaning.
        """
        # Replace potentially problematic phrases with neutral alternatives
        replacements = [
            # Clothing/physical state references that might trigger filters (more flexible patterns)
            (r'pants?\s+still\s+down', '[clothing state]'),
            (r'pants?\s+down', '[clothing state]'),
            (r'down\s+pants?', '[clothing state]'),
            (r'still\s+down', '[state]'),
            (r'pants?\s+still', '[clothing state]'),
            # More general patterns (case insensitive, word boundaries)
            (r'\b(pants?|trousers?)\s+(down|off|removed|lowered)\b', '[clothing reference]'),
            # Kissing/intimate actions (contextual)
            (r'kisses?\s+(him|her|them)\s+on\s+the\s+lips?', '[affectionate gesture]'),
            (r'kiss(es|ed|ing)?\s+(him|her|them)', '[affectionate gesture]'),
            (r'kiss(es|ed|ing)?\s+on\s+the\s+lips?', '[affectionate gesture]'),
            # Other potentially sensitive phrases
            (r'\b(grabs?|grabbed|grabbing)\s+(him|her|them)\b', '[takes hold]'),
            # Additional patterns that might trigger filters
            (r'\b(staggers?|staggered|staggering)\s+back\b', '[moves back]'),
        ]
        
        sanitized = text
        for pattern, replacement in replacements:
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
        
        return sanitized
    
    def _filter_problematic_dialogues(self, dialogues: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        Filter out dialogues that are likely to trigger content filters.
        
        Args:
            dialogues: List of dialogue dictionaries
            
        Returns:
            Filtered list of dialogues
        """
        filtered = []
        problematic_patterns = [
            # Clothing/physical state
            r'pants?\s+still\s+down',
            r'pants?\s+down',
            r'down\s+pants?',
            r'pants?\s+off',
            r'trousers?\s+(down|off)',
            # Intimate actions
            r'kisses?\s+(him|her|them)\s+on\s+the\s+lips?',
            r'kiss(es|ed|ing)?\s+(him|her|them)',
            r'kiss(es|ed|ing)?\s+on\s+the\s+lips?',
            r'grabs?\s+(him|her|them)',
            r'grabbed\s+(him|her|them)',
            # Potentially problematic words/phrases
            r'\b(sexual|sex|naked|nude|undress|strip)\b',
            r'\b(rape|assault|abuse)\b',
            # Physical descriptions that might trigger
            r'stagger(ed|ing|s)?\s+back',
            r'falls?\s+(down|over)',
        ]
        
        for dialogue_entry in dialogues:
            dialogue_text = dialogue_entry.get('dialogue', '')
            context_text = dialogue_entry.get('context', '')
            combined = f"{dialogue_text} {context_text}".lower()
            
            # Check if dialogue contains problematic patterns
            is_problematic = False
            for pattern in problematic_patterns:
                if re.search(pattern, combined, re.IGNORECASE):
                    is_problematic = True
                    logger.debug(f"Filtering out problematic dialogue: {dialogue_text[:50]}...")
                    break
            
            if not is_problematic:
                filtered.append(dialogue_entry)
        
        return filtered
    
    def analyze_character(self, character_name: str, dialogues: List[Dict[str, str]], retry_without_problematic: bool = True, max_dialogues: int = 50) -> Dict:
        """
        Analyze a character's personality using GPT API.
        
        Args:
            character_name: Name of the character
            dialogues: List of dialogue dictionaries with 'dialogue' and 'context' keys
            retry_without_problematic: If True, remove problematic dialogues and retry if content filter triggers
            max_dialogues: Maximum number of dialogues to include in analysis (to reduce token count)
            
        Returns:
            Dictionary with personality scores and justifications
        """
        logger.info(f"Analyzing character: {character_name} ({len(dialogues)} total dialogues)")
        
        # First, filter out problematic dialogues proactively
        safe_dialogues = self._filter_problematic_dialogues(dialogues)
        if len(safe_dialogues) < len(dialogues):
            logger.info(f"Proactively filtered {len(dialogues) - len(safe_dialogues)} problematic dialogue(s) for {character_name}")
        
        # Limit the number of dialogues to reduce token count and avoid content filter issues
        if len(safe_dialogues) > max_dialogues:
            logger.info(f"Limiting to {max_dialogues} dialogues (from {len(safe_dialogues)}) for {character_name}")
            safe_dialogues = safe_dialogues[:max_dialogues]
        
        if len(safe_dialogues) == 0:
            raise Exception(f"No safe dialogues remaining for {character_name} after filtering")
        
        # Aggregate dialogues
        all_dialogues_text = []
        for idx, dialogue_entry in enumerate(safe_dialogues, 1):
            dialogue_text = dialogue_entry.get('dialogue', '')
            context = dialogue_entry.get('context', '')
            
            dialogue_block = f"[Dialogue {idx}]"
            if context:
                dialogue_block += f"\nContext: {context}\n"
            dialogue_block += f"Dialogue: {dialogue_text}"
            all_dialogues_text.append(dialogue_block)
        
        combined_text = "\n\n".join(all_dialogues_text)
        
        # Try with filtered and limited dialogues
        try:
            return self._make_api_call(character_name, combined_text, is_sanitized=False)
        except Exception as e:
            error_str = str(e)
            # Check if it's a content filter error
            if "content_filter" in error_str.lower() or "content management policy" in error_str.lower():
                if retry_without_problematic and len(safe_dialogues) > 10:
                    logger.warning(f"Content filter triggered for {character_name}, further reducing dialogues and retrying...")
                    # Further reduce dialogues - take only first 20
                    further_filtered = safe_dialogues[:20]
                    logger.info(f"Reducing to {len(further_filtered)} dialogues for {character_name}")
                    
                    # Rebuild combined text
                    filtered_text = []
                    for idx, dialogue_entry in enumerate(further_filtered, 1):
                        dialogue_block = f"[Dialogue {idx}]"
                        context = dialogue_entry.get('context', '')
                        dialogue_text = dialogue_entry.get('dialogue', '')
                        if context:
                            dialogue_block += f"\nContext: {context}\n"
                        dialogue_block += f"Dialogue: {dialogue_text}"
                        filtered_text.append(dialogue_block)
                    
                    combined_text_filtered = "\n\n".join(filtered_text)
                    
                    try:
                        return self._make_api_call(character_name, combined_text_filtered, is_sanitized=False)
                    except Exception as retry_error:
                        logger.error(f"Retry with reduced dialogues also failed for {character_name}: {str(retry_error)}")
                        raise
                else:
                    raise
            else:
                raise
    
    def _make_api_call(self, character_name: str, combined_text: str, is_sanitized: bool = False) -> Dict:
        """
        Make the actual API call to Azure OpenAI.
        
        Args:
            character_name: Name of the character
            combined_text: Combined dialogue text
            is_sanitized: Whether the content has been sanitized
            
        Returns:
            Dictionary with personality scores and justifications
        """
        # Create the prompt
        prompt = self._create_analysis_prompt(character_name, combined_text)
        
        # Build Azure OpenAI API URL
        url = f"{self.endpoint.rstrip('/')}/openai/deployments/{self.model}/chat/completions?api-version={self.api_version}"
        
        headers = {
            "Content-Type": "application/json",
            "api-key": self.api_key
        }
        
        system_message = "You are an expert character analyst. Analyze characters based on their dialogues and provide detailed personality assessments with specific examples. Focus on the character's personality traits, communication style, and behavioral patterns from their dialogues."
        
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": system_message
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "response_format": {"type": "json_object"}
            # Note: gpt-5-nano only supports default temperature (1), so we don't set it
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            
            # Check for content filter errors before raising
            if response.status_code == 400:
                try:
                    error_data = response.json()
                    if error_data.get("error", {}).get("code") == "content_filter":
                        # Raise HTTPError to be caught by analyze_character
                        from requests.exceptions import HTTPError
                        raise HTTPError(response=response)
                except json.JSONDecodeError:
                    pass
            
            response.raise_for_status()
            
            response_data = response.json()
            
            if not response_data.get("choices") or not response_data["choices"][0].get("message"):
                raise ValueError(f"Unexpected response format: {response_data}")
            
            result_text = response_data["choices"][0]["message"]["content"]
            
            # Clean JSON response (remove markdown code blocks if present)
            result_text = re.sub(r'```json\n?', '', result_text)
            result_text = re.sub(r'```\n?', '', result_text).strip()
            
            result = json.loads(result_text)
            
            if is_sanitized:
                logger.info(f"Successfully analyzed {character_name} (with sanitized content)")
            else:
                logger.info(f"Successfully analyzed {character_name}")
            return result
            
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP error: {e.response.status_code}"
            try:
                error_data = e.response.json()
                error_msg += f" - {json.dumps(error_data)}"
            except:
                error_msg += f" - {e.response.text}"
            raise Exception(error_msg)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error for {character_name}: {str(e)}")
            raise
        except Exception as e:
            raise
    
    def _create_analysis_prompt(self, character_name: str, dialogues_text: str) -> str:
        """Create the prompt for GPT analysis."""
        prompt = f"""Analyze the personality of the character "{character_name}" based on their dialogues below.

CHARACTER DIALOGUES:
{dialogues_text}

Please analyze this character on the following 8 personality metrics (scale 0-10):

1. Humor/Sarcasm - How much does the character use humor, wit, or sarcasm?
2. Logic/Rationality - How logical, rational, and analytical is the character?
3. Optimism - How positive and optimistic is the character's outlook?
4. Rebelliousness - How much does the character challenge authority or norms?
5. Emotional Expression - How emotionally expressive and open is the character?
6. Confidence - How self-assured and confident is the character?
7. Verbosity - How talkative and wordy is the character?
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
        "humor": "<explanation with specific dialogue example>",
        "logic": "<explanation with specific dialogue example>",
        "optimism": "<explanation with specific dialogue example>",
        "rebelliousness": "<explanation with specific dialogue example>",
        "emotional_expression": "<explanation with specific dialogue example>",
        "confidence": "<explanation with specific dialogue example>",
        "verbosity": "<explanation with specific dialogue example>",
        "formality": "<explanation with specific dialogue example>"
    }}
}}

Make sure to include actual quotes from the dialogues in your justifications to support each score."""
        
        return prompt


def save_results(character_data: Dict, output_path: str):
    """
    Save character analysis results to a JSON file.
    
    Args:
        character_data: Dictionary with character analysis data
        output_path: Path to output JSON file
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as file:
            json.dump(character_data, file, indent=2, ensure_ascii=False)
        logger.info(f"Results saved to {output_path}")
    except Exception as e:
        logger.error(f"Error saving results: {str(e)}")
        raise


def main():
    """Main function to orchestrate the character analysis process."""
    script_path = "Script.txt"
    output_path = "character_profiles.json"
    
    logger.info("Starting character analysis...")
    
    # Parse script
    parser = ScriptParser(script_path)
    character_dialogues = parser.parse_script()
    
    if not character_dialogues:
        logger.warning("No characters found in script. Please check the script format.")
        return
    
    # Filter out scene headers and non-character entries
    filtered_characters = {}
    scene_indicators = ['INT.', 'EXT.', 'FADE', 'MONTAGE', 'SCENE', 'MOMENTS LATER', 'CONTINUOUS']
    for char_name, dialogues in character_dialogues.items():
        # Skip if it's a scene header or script direction
        if any(indicator in char_name.upper() for indicator in scene_indicators):
            logger.debug(f"Skipping scene header/direction: {char_name}")
            continue
        # Skip if character name is too long (likely description)
        if len(char_name) > 60:
            continue
        # Skip characters with less than 10 dialogues
        if len(dialogues) < 10:
            logger.debug(f"Skipping {char_name}: only {len(dialogues)} dialogues (minimum 10 required)")
            continue
        filtered_characters[char_name] = dialogues
    
    logger.info(f"Filtered to {len(filtered_characters)} characters (from {len(character_dialogues)} entries)")
    character_dialogues = filtered_characters
    
    if not character_dialogues:
        logger.warning("No valid characters found after filtering. Please check the script format.")
        return
    
    # Initialize analyzer with Azure OpenAI
    try:
        analyzer = CharacterAnalyzer()
    except ValueError as e:
        logger.error(str(e))
        raise ValueError("Please set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_APIKEY in your .env file or environment")
    
    # Analyze each character
    results = {}
    for character_name, dialogues in character_dialogues.items():
        logger.info(f"Processing {character_name} ({len(dialogues)} dialogue blocks)")
        
        try:
            analysis = analyzer.analyze_character(character_name, dialogues)
            
            # Combine dialogues with analysis
            results[character_name] = {
                "dialogues": dialogues,
                "personality_scores": analysis.get("personality_scores", {}),
                "justifications": analysis.get("justifications", {})
            }
            
        except Exception as e:
            logger.error(f"Failed to analyze {character_name}: {str(e)}")
            # Continue with other characters
            results[character_name] = {
                "dialogues": dialogues,
                "personality_scores": {},
                "justifications": {},
                "error": str(e)
            }
    
    # Save results
    save_results(results, output_path)
    
    logger.info("Character analysis complete!")
    logger.info(f"Analyzed {len(results)} characters")
    logger.info(f"Results saved to {output_path}")


if __name__ == "__main__":
    main()
