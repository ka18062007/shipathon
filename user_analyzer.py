"""
User Analyzer Script

This script analyzes WhatsApp users' communication styles using Azure OpenAI GPT API
on the same 8 personality metrics used for movie character analysis.
"""

import os
import json
import logging
import re
import time
import requests
from typing import Dict, List, Optional
from dotenv import load_dotenv
from tqdm import tqdm
import matplotlib.pyplot as plt
import numpy as np

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class UserAnalyzer:
    """Analyzes user communication styles using Azure OpenAI GPT API."""
    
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
        
        # Rate limiting settings
        self.delay_between_calls = 1.0  # seconds
        self.max_retries = 3
        self.retry_delay_base = 2.0  # base delay for exponential backoff
    
    def clean_messages_for_analysis(self, username: str, messages: List[str]) -> List[str]:
        """
        Clean messages to remove user's own name and WhatsApp artifacts.
        
        Args:
            username: Name of the user
            messages: List of message strings
            
        Returns:
            List of cleaned messages
        """
        cleaned_messages = []
        
        # Extract name variations (e.g., "Arnav Garg IITD" -> ["Arnav", "Garg", "Arnav Garg"])
        name_parts = username.split()
        name_variations = []
        if len(name_parts) >= 1:
            name_variations.append(name_parts[0])  # First name
        if len(name_parts) >= 2:
            name_variations.append(' '.join(name_parts[:2]))  # First + Last
        name_variations.append(username)  # Full name
        # Add IITD variations
        if 'IITD' in username:
            name_variations.extend([n.replace(' IITD', '') for n in name_variations if 'IITD' in n])
        
        # WhatsApp timestamp/username pattern: [DD/MM/YY, HH:MM:SS AM/PM] Username: ...
        whatsapp_pattern = re.compile(
            r'\[?\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM)\]\s*[^:]+:\s*',
            re.IGNORECASE
        )
        
        for message in messages:
            # Remove WhatsApp timestamp/username patterns
            cleaned = whatsapp_pattern.sub('', message)
            
            # Remove user's own name variations (case-insensitive)
            for name_var in name_variations:
                if name_var and len(name_var) > 2:  # Only remove names longer than 2 chars
                    # Word boundary regex to match whole words only
                    pattern = r'\b' + re.escape(name_var) + r'\b'
                    cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
            
            # Remove "POLL: ... OPTION: Username" patterns (remove user's name from poll options)
            cleaned = re.sub(rf'OPTION:\s*{re.escape(username)}[^\]]*', '', cleaned, flags=re.IGNORECASE)
            
            # Clean up extra whitespace
            cleaned = re.sub(r'\s+', ' ', cleaned).strip()
            
            # Only add if message still has meaningful content (at least 3 characters)
            if cleaned and len(cleaned) >= 3:
                cleaned_messages.append(cleaned)
        
        return cleaned_messages
    
    def analyze_user(self, username: str, messages: List[str], max_messages: int = 250) -> Dict:
        """
        Analyze a user's communication style using GPT API.
        
        Args:
            username: Name of the user
            messages: List of cleaned message strings
            max_messages: Maximum number of messages to include (to reduce token count)
            
        Returns:
            Dictionary with personality scores and justifications
        """
        logger.info(f"Analyzing user: {username} ({len(messages)} messages available)")
        
        # Clean messages to remove user's own name and WhatsApp artifacts
        cleaned_messages = self.clean_messages_for_analysis(username, messages)
        logger.info(f"After cleaning: {len(cleaned_messages)} messages for {username}")
        
        if not cleaned_messages:
            raise ValueError(f"No valid messages found for {username} after cleaning")
        
        # Limit messages to avoid token limits, but increase sample size
        if len(cleaned_messages) > max_messages:
            logger.info(f"Limiting to {max_messages} messages (from {len(cleaned_messages)}) for {username}")
            cleaned_messages = cleaned_messages[:max_messages]
        
        # Combine messages into text
        combined_text = "\n\n".join([f"[Message {i+1}] {msg}" for i, msg in enumerate(cleaned_messages)])
        
        # Create the prompt (same as character analysis)
        prompt = self._create_analysis_prompt(username, combined_text)
        
        # Make API call with retry logic
        for attempt in range(self.max_retries):
            try:
                result = self._make_api_call(username, prompt)
                return result
            except Exception as e:
                error_str = str(e)
                if attempt < self.max_retries - 1:
                    # Calculate exponential backoff delay
                    delay = self.retry_delay_base * (2 ** attempt)
                    logger.warning(f"Attempt {attempt + 1} failed for {username}: {str(e)}")
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    logger.error(f"All retry attempts failed for {username}: {str(e)}")
                    raise
    
    def _make_api_call(self, username: str, prompt: str) -> Dict:
        """
        Make the actual API call to Azure OpenAI.
        
        Args:
            username: Name of the user
            prompt: Analysis prompt
            
        Returns:
            Dictionary with personality scores and justifications
        """
        # Build Azure OpenAI API URL
        url = f"{self.endpoint.rstrip('/')}/openai/deployments/{self.model}/chat/completions?api-version={self.api_version}"
        
        headers = {
            "Content-Type": "application/json",
            "api-key": self.api_key
        }
        
        system_message = "You are an expert communication style analyst. Analyze users based on their messages and provide detailed personality assessments with specific examples."
        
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
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        
        # Check for content filter errors
        if response.status_code == 400:
            try:
                error_data = response.json()
                if error_data.get("error", {}).get("code") == "content_filter":
                    from requests.exceptions import HTTPError
                    raise HTTPError(response=response)
            except:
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
        
        logger.info(f"Successfully analyzed {username}")
        return result
    
    def _create_analysis_prompt(self, username: str, messages_text: str) -> str:
        """Create the prompt for GPT analysis (same as character analysis)."""
        prompt = f"""Analyze the communication style of the user "{username}" based on their messages below.

USER MESSAGES:
{messages_text}

Please analyze this user on the following 8 personality metrics (scale 0-10):

1. Humor/Sarcasm - How much does the user use humor, wit, or sarcasm?
2. Logic/Rationality - How logical, rational, and analytical is the user?
3. Optimism - How positive and optimistic is the user's outlook?
4. Rebelliousness - How much does the user challenge authority or norms?
5. Emotional Expression - How emotionally expressive and open is the user?
6. Confidence - How self-assured and confident is the user?
7. Verbosity - How talkative and wordy is the user?
8. Formality - How formal or informal is the user's speech style?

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
        "humor": "<explanation with specific message example>",
        "logic": "<explanation with specific message example>",
        "optimism": "<explanation with specific message example>",
        "rebelliousness": "<explanation with specific message example>",
        "emotional_expression": "<explanation with specific message example>",
        "confidence": "<explanation with specific message example>",
        "verbosity": "<explanation with specific message example>",
        "formality": "<explanation with specific message example>"
    }}
}}

Make sure to include actual quotes from the messages in your justifications to support each score."""
        
        return prompt


def load_user_data(filename: str) -> Dict:
    """Load cleaned user messages from JSON file."""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        logger.info(f"Loaded user data from {filename}")
        return data
    except Exception as e:
        logger.error(f"Error loading {filename}: {str(e)}")
        raise


def analyze_all_users(user_data: Dict, analyzer: UserAnalyzer) -> Dict:
    """
    Analyze all users with progress tracking.
    
    Args:
        user_data: Dictionary with user messages
        analyzer: UserAnalyzer instance
        
    Returns:
        Dictionary with analysis results for all users
    """
    results = {}
    
    # Create progress bar
    users_list = list(user_data.keys())
    with tqdm(total=len(users_list), desc="Analyzing users", unit="user") as pbar:
        for username, data in user_data.items():
            messages = data.get('messages', [])
            message_count = data.get('total_count', len(messages))
            
            if not messages:
                logger.warning(f"No messages found for {username}, skipping...")
                pbar.update(1)
                continue
            
            try:
                analysis = analyzer.analyze_user(username, messages)
                
                # Get sample messages (first 5)
                sample_messages = messages[:5]
                
                results[username] = {
                    "message_count": message_count,
                    "personality_scores": analysis.get("personality_scores", {}),
                    "justifications": analysis.get("justifications", {}),
                    "sample_messages": sample_messages
                }
                
                logger.info(f"Successfully analyzed {username}")
                
            except Exception as e:
                logger.error(f"Failed to analyze {username}: {str(e)}")
                results[username] = {
                    "message_count": message_count,
                    "personality_scores": {},
                    "justifications": {},
                    "sample_messages": messages[:5] if messages else [],
                    "error": str(e)
                }
            
            # Rate limiting delay
            time.sleep(analyzer.delay_between_calls)
            pbar.update(1)
    
    return results


def save_results(results: Dict, filename: str):
    """Save analysis results to JSON file."""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Results saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving {filename}: {str(e)}")
        raise


def load_profiles(filename: str) -> Dict:
    """Load character or user profiles from JSON file."""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        logger.info(f"Loaded profiles from {filename}")
        return data
    except Exception as e:
        logger.error(f"Error loading {filename}: {str(e)}")
        raise


def compare_profiles(character_profiles: Dict, user_profiles: Dict) -> Dict:
    """
    Compare character and user profiles.
    
    Args:
        character_profiles: Dictionary with character profiles
        user_profiles: Dictionary with user profiles
        
    Returns:
        Dictionary with comparison results
    """
    comparison = {}
    
    for username, user_data in user_profiles.items():
        user_scores = user_data.get("personality_scores", {})
        if not user_scores:
            continue
        
        # Find best matching character
        best_match = None
        best_score = 0
        
        for char_name, char_data in character_profiles.items():
            char_scores = char_data.get("personality_scores", {})
            if not char_scores:
                continue
            
            # Calculate similarity (Euclidean distance in personality space)
            similarity = 0
            count = 0
            for metric in UserAnalyzer.PERSONALITY_METRICS:
                if metric in user_scores and metric in char_scores:
                    diff = abs(user_scores[metric] - char_scores[metric])
                    similarity += (10 - diff)  # Higher score for smaller difference
                    count += 1
            
            if count > 0:
                avg_similarity = similarity / count
                if avg_similarity > best_score:
                    best_score = avg_similarity
                    best_match = char_name
        
        comparison[username] = {
            "best_match_character": best_match,
            "similarity_score": round(best_score, 2),
            "user_scores": user_scores,
            "character_scores": character_profiles.get(best_match, {}).get("personality_scores", {}) if best_match else {}
        }
    
    return comparison


def create_radar_chart(username: str, user_scores: Dict, character_scores: Dict, 
                      character_name: str, output_dir: str = "charts"):
    """
    Create a radar chart comparing user and character personalities.
    
    Args:
        username: Name of the user
        user_scores: User's personality scores
        character_scores: Character's personality scores
        character_name: Name of the character
        output_dir: Directory to save charts
    """
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Metrics
    metrics = UserAnalyzer.PERSONALITY_METRICS
    metric_labels = [
        "Humor/Sarcasm",
        "Logic/Rationality",
        "Optimism",
        "Rebelliousness",
        "Emotional Expression",
        "Confidence",
        "Verbosity",
        "Formality"
    ]
    
    # Get scores
    user_values = [user_scores.get(metric, 0) for metric in metrics]
    char_values = [character_scores.get(metric, 0) for metric in metrics]
    
    # Number of variables
    num_vars = len(metrics)
    
    # Compute angle for each axis
    angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
    
    # Complete the circle
    user_values += user_values[:1]
    char_values += char_values[:1]
    angles += angles[:1]
    
    # Create figure
    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
    
    # Plot user
    ax.plot(angles, user_values, 'o-', linewidth=2, label=username, color='blue')
    ax.fill(angles, user_values, alpha=0.25, color='blue')
    
    # Plot character
    ax.plot(angles, char_values, 'o-', linewidth=2, label=character_name, color='red')
    ax.fill(angles, char_values, alpha=0.25, color='red')
    
    # Add labels
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metric_labels, fontsize=10)
    ax.set_ylim(0, 10)
    ax.set_yticks([2, 4, 6, 8, 10])
    ax.set_yticklabels(['2', '4', '6', '8', '10'], fontsize=8)
    ax.grid(True)
    
    # Add title
    plt.title(f'{username} vs {character_name} - Personality Comparison', 
              size=14, fontweight='bold', pad=20)
    
    # Add legend
    plt.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))
    
    # Save figure
    filename = f"{output_dir}/{username}_vs_{character_name.replace(' ', '_')}.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"Saved radar chart to {filename}")


def generate_all_charts(comparison: Dict, character_profiles: Dict, output_dir: str = "charts"):
    """Generate radar charts for all user-character comparisons."""
    logger.info("Generating radar charts...")
    
    for username, comp_data in comparison.items():
        best_match = comp_data.get("best_match_character")
        if not best_match:
            continue
        
        user_scores = comp_data.get("user_scores", {})
        character_scores = comp_data.get("character_scores", {})
        
        if user_scores and character_scores:
            try:
                create_radar_chart(username, user_scores, character_scores, best_match, output_dir)
            except Exception as e:
                logger.error(f"Error creating chart for {username}: {str(e)}")


def main():
    """Main function."""
    user_data_file = "user_messages_cleaned.json"
    output_file = "user_profiles.json"
    character_profiles_file = "character_profiles.json"
    comparison_file = "user_character_comparison.json"
    
    logger.info("Starting user analysis...")
    
    # Load user data
    user_data = load_user_data(user_data_file)
    
    if not user_data:
        logger.warning("No user data found!")
        return
    
    # Initialize analyzer
    try:
        analyzer = UserAnalyzer()
    except ValueError as e:
        logger.error(str(e))
        raise ValueError("Please set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_APIKEY in your .env file")
    
    # Analyze all users
    results = analyze_all_users(user_data, analyzer)
    
    # Save results
    save_results(results, output_file)
    
    # Load character profiles for comparison
    try:
        character_profiles = load_profiles(character_profiles_file)
        
        # Compare profiles
        comparison = compare_profiles(character_profiles, results)
        
        # Save comparison
        save_results(comparison, comparison_file)
        
        # Generate radar charts
        generate_all_charts(comparison, character_profiles)
        
        logger.info("=" * 60)
        logger.info("Analysis Summary:")
        logger.info(f"Users analyzed: {len(results)}")
        logger.info(f"Character matches found: {len([c for c in comparison.values() if c.get('best_match_character')])}")
        logger.info("=" * 60)
        
    except FileNotFoundError:
        logger.warning(f"Character profiles file not found: {character_profiles_file}")
        logger.info("Skipping comparison and chart generation")
    
    logger.info("User analysis complete!")


if __name__ == "__main__":
    main()
