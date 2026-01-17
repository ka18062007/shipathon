"""
Re-analyze specific characters that failed due to content filter or other errors.
"""

import json
import logging
from character_analyzer import CharacterAnalyzer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def reanalyze_specific_characters(target_characters=None):
    """
    Re-analyze specific characters.
    
    Args:
        target_characters: List of character names to re-analyze. If None, analyzes RAJU'S MOTHER and RANCHO.
    """
    input_file = "character_profiles.json"
    output_file = "character_profiles.json"
    
    # Default to RAJU'S MOTHER and RANCHO
    if target_characters is None:
        target_characters = ["RAJU'S MOTHER", "RANCHO"]
    
    # Load existing profiles
    with open(input_file, 'r', encoding='utf-8') as f:
        profiles = json.load(f)
    
    # Find target characters
    characters_to_analyze = {}
    for char_name in target_characters:
        if char_name in profiles:
            characters_to_analyze[char_name] = profiles[char_name]["dialogues"]
            logger.info(f"Found character to re-analyze: {char_name} ({len(profiles[char_name]['dialogues'])} dialogues)")
        else:
            logger.warning(f"Character '{char_name}' not found in profiles")
    
    if not characters_to_analyze:
        logger.info("No characters found to re-analyze!")
        return
    
    logger.info(f"Re-analyzing {len(characters_to_analyze)} characters: {list(characters_to_analyze.keys())}")
    
    # Initialize analyzer
    try:
        analyzer = CharacterAnalyzer()
    except ValueError as e:
        logger.error(str(e))
        return
    
    # Re-analyze each character
    for char_name, dialogues in characters_to_analyze.items():
        logger.info(f"Re-analyzing {char_name}...")
        try:
            analysis = analyzer.analyze_character(char_name, dialogues)
            
            # Update the profile
            profiles[char_name]["personality_scores"] = analysis.get("personality_scores", {})
            profiles[char_name]["justifications"] = analysis.get("justifications", {})
            if "error" in profiles[char_name]:
                del profiles[char_name]["error"]
            
            logger.info(f"Successfully re-analyzed {char_name}")
            
        except Exception as e:
            logger.error(f"Failed to re-analyze {char_name}: {str(e)}")
            profiles[char_name]["error"] = str(e)
    
    # Save updated profiles
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Updated profiles saved to {output_file}")


if __name__ == "__main__":
    reanalyze_specific_characters()
