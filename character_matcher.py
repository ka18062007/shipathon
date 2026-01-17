"""
Character Matcher Script

This script matches WhatsApp users to movie characters using multiple
similarity calculation methods and generates comprehensive reports and visualizations.
"""

import os
import json
import logging
import numpy as np
from typing import Dict, List, Tuple, Optional
from sklearn.metrics.pairwise import cosine_similarity
import matplotlib.pyplot as plt
import seaborn as sns

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Personality metrics (same as used in analysis)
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

# Default weights for weighted scoring (can be customized)
DEFAULT_WEIGHTS = {
    "humor": 1.0,
    "logic": 1.0,
    "optimism": 1.0,
    "rebelliousness": 1.0,
    "emotional_expression": 1.0,
    "confidence": 1.0,
    "verbosity": 1.0,
    "formality": 1.0
}


class CharacterMatcher:
    """Matches users to characters using multiple similarity methods."""
    
    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        Initialize matcher.
        
        Args:
            weights: Custom weights for personality traits (default: all 1.0)
        """
        self.weights = weights or DEFAULT_WEIGHTS.copy()
    
    def extract_personality_vector(self, profile: Dict) -> np.ndarray:
        """
        Extract personality scores as a vector.
        
        Args:
            profile: User or character profile dictionary
            
        Returns:
            numpy array of personality scores
        """
        scores = profile.get("personality_scores", {})
        vector = np.array([scores.get(metric, 0) for metric in PERSONALITY_METRICS])
        return vector
    
    def euclidean_distance(self, user_vector: np.ndarray, char_vector: np.ndarray) -> float:
        """
        Calculate Euclidean distance between personality vectors.
        Lower distance = more similar.
        
        Args:
            user_vector: User's personality vector
            char_vector: Character's personality vector
            
        Returns:
            Euclidean distance
        """
        return np.linalg.norm(user_vector - char_vector)
    
    def cosine_similarity_score(self, user_vector: np.ndarray, char_vector: np.ndarray) -> float:
        """
        Calculate cosine similarity between personality vectors.
        Higher score = more similar (0-1 range).
        
        Args:
            user_vector: User's personality vector
            char_vector: Character's personality vector
            
        Returns:
            Cosine similarity score (0-1)
        """
        # Reshape for sklearn
        user_reshaped = user_vector.reshape(1, -1)
        char_reshaped = char_vector.reshape(1, -1)
        similarity = cosine_similarity(user_reshaped, char_reshaped)[0][0]
        return float(similarity)
    
    def weighted_score(self, user_vector: np.ndarray, char_vector: np.ndarray) -> float:
        """
        Calculate weighted similarity score.
        Higher score = more similar (0-1 range).
        
        Args:
            user_vector: User's personality vector
            char_vector: Character's personality vector
            
        Returns:
            Weighted similarity score (0-1)
        """
        # Calculate weighted differences
        weights_array = np.array([self.weights.get(metric, 1.0) for metric in PERSONALITY_METRICS])
        differences = np.abs(user_vector - char_vector)
        weighted_diff = np.sum(weights_array * differences) / np.sum(weights_array)
        
        # Convert to similarity score (0-1, where 1 is perfect match)
        # Max possible difference is 10 (0 to 10 scale)
        similarity = 1.0 - (weighted_diff / 10.0)
        return max(0.0, min(1.0, similarity))  # Clamp to [0, 1]
    
    def manhattan_distance(self, user_vector: np.ndarray, char_vector: np.ndarray) -> float:
        """
        Calculate Manhattan (L1) distance between personality vectors.
        Lower distance = more similar.
        
        Args:
            user_vector: User's personality vector
            char_vector: Character's personality vector
            
        Returns:
            Manhattan distance
        """
        return np.sum(np.abs(user_vector - char_vector))
    
    def calculate_all_similarities(self, user_vector: np.ndarray, char_vector: np.ndarray) -> Dict:
        """
        Calculate all similarity metrics.
        
        Args:
            user_vector: User's personality vector
            char_vector: Character's personality vector
            
        Returns:
            Dictionary with all similarity metrics
        """
        return {
            "euclidean_distance": float(self.euclidean_distance(user_vector, char_vector)),
            "cosine_similarity": self.cosine_similarity_score(user_vector, char_vector),
            "weighted_score": self.weighted_score(user_vector, char_vector),
            "manhattan_distance": float(self.manhattan_distance(user_vector, char_vector))
        }
    
    def calculate_personality_overlap(self, user_profile: Dict, char_profile: Dict) -> Dict:
        """
        Calculate detailed personality trait overlap.
        
        Args:
            user_profile: User profile dictionary
            char_profile: Character profile dictionary
            
        Returns:
            Dictionary with trait-by-trait comparison
        """
        user_scores = user_profile.get("personality_scores", {})
        char_scores = char_profile.get("personality_scores", {})
        
        overlap = {}
        for metric in PERSONALITY_METRICS:
            user_val = user_scores.get(metric, 0)
            char_val = char_scores.get(metric, 0)
            overlap[metric] = {
                "user": user_val,
                "character": char_val,
                "diff": abs(user_val - char_val)
            }
        
        return overlap
    
    def find_best_match(self, similarities: List[Dict]) -> Tuple[str, float]:
        """
        Find best matching character based on cosine similarity.
        
        Args:
            similarities: List of similarity dictionaries
            
        Returns:
            Tuple of (character_name, best_score)
        """
        best_char = None
        best_score = -1
        
        for match in similarities:
            score = match.get("cosine_similarity", 0)
            if score > best_score:
                best_score = score
                best_char = match.get("character")
        
        return best_char, best_score
    
    def generate_reasoning(self, user_profile: Dict, char_profile: Dict, 
                          overlap: Dict) -> Tuple[str, List[str], List[str]]:
        """
        Generate reasoning for the match.
        
        Args:
            user_profile: User profile
            char_profile: Character profile
            overlap: Personality overlap dictionary
            
        Returns:
            Tuple of (reasoning, key_similarities, key_differences)
        """
        user_scores = user_profile.get("personality_scores", {})
        char_scores = char_profile.get("personality_scores", {})
        
        # Find similar traits (difference < 2)
        similar_traits = []
        different_traits = []
        
        for metric in PERSONALITY_METRICS:
            diff = overlap[metric]["diff"]
            metric_label = metric.replace("_", " ").title()
            
            if diff < 2:
                similar_traits.append(f"Both have similar {metric_label} (user: {user_scores.get(metric, 0):.1f}, character: {char_scores.get(metric, 0):.1f})")
            elif diff > 3:
                user_val = user_scores.get(metric, 0)
                char_val = char_scores.get(metric, 0)
                if user_val > char_val:
                    different_traits.append(f"User is more {metric_label} ({user_val:.1f} vs {char_val:.1f})")
                else:
                    different_traits.append(f"Character is more {metric_label} ({char_val:.1f} vs {user_val:.1f})")
        
        # Generate reasoning text
        reasoning = f"You match this character because of "
        
        if similar_traits:
            top_similar = similar_traits[:2]
            reasoning += f"{top_similar[0].split('(')[0].strip()}, "
            if len(top_similar) > 1:
                reasoning += f"and {top_similar[1].split('(')[0].strip()}"
            else:
                reasoning = reasoning.rstrip(", ")
        else:
            reasoning += "overall personality alignment"
        
        reasoning += "."
        
        return reasoning, similar_traits[:3], different_traits[:3]
    
    def match_user_to_all_characters(self, user_profile: Dict, 
                                    character_profiles: Dict) -> Dict:
        """
        Match a single user to all characters.
        
        Args:
            user_profile: User profile dictionary
            character_profiles: Dictionary of all character profiles
            
        Returns:
            Match results dictionary
        """
        user_vector = self.extract_personality_vector(user_profile)
        all_matches = []
        
        for char_name, char_profile in character_profiles.items():
            char_vector = self.extract_personality_vector(char_profile)
            
            # Calculate all similarity metrics
            similarities = self.calculate_all_similarities(user_vector, char_vector)
            
            # Calculate personality overlap
            overlap = self.calculate_personality_overlap(user_profile, char_profile)
            
            all_matches.append({
                "character": char_name,
                **similarities,
                "personality_overlap": overlap
            })
        
        # Sort by cosine similarity (descending)
        all_matches.sort(key=lambda x: x.get("cosine_similarity", 0), reverse=True)
        
        # Find best match
        best_char, best_score = self.find_best_match(all_matches)
        
        # Generate reasoning
        best_char_profile = character_profiles.get(best_char, {})
        best_overlap = self.calculate_personality_overlap(user_profile, best_char_profile)
        reasoning, similarities, differences = self.generate_reasoning(
            user_profile, best_char_profile, best_overlap
        )
        
        return {
            "best_match": best_char,
            "match_score": best_score,
            "all_matches": all_matches,
            "reasoning": reasoning,
            "key_similarities": similarities,
            "key_differences": differences
        }


def load_profiles(filename: str) -> Dict:
    """Load profiles from JSON file."""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        logger.info(f"Loaded {len(data)} profiles from {filename}")
        return data
    except Exception as e:
        logger.error(f"Error loading {filename}: {str(e)}")
        raise


def match_all_users(user_profiles: Dict, character_profiles: Dict) -> Dict:
    """
    Match all users to all characters.
    
    Args:
        user_profiles: Dictionary of user profiles
        character_profiles: Dictionary of character profiles
        
    Returns:
        Dictionary with match results for all users
    """
    matcher = CharacterMatcher()
    results = {}
    
    logger.info(f"Matching {len(user_profiles)} users to {len(character_profiles)} characters...")
    
    for username, user_profile in user_profiles.items():
        if not user_profile.get("personality_scores"):
            logger.warning(f"Skipping {username}: no personality scores")
            continue
        
        logger.info(f"Matching {username}...")
        results[username] = matcher.match_user_to_all_characters(user_profile, character_profiles)
    
    return results


def save_results(results: Dict, filename: str):
    """Save match results to JSON file."""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Results saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving {filename}: {str(e)}")
        raise


def create_radar_chart(username: str, user_profile: Dict, char_name: str, 
                      char_profile: Dict, output_dir: str = "charts"):
    """Create side-by-side radar chart comparing user and character."""
    os.makedirs(output_dir, exist_ok=True)
    
    user_scores = user_profile.get("personality_scores", {})
    char_scores = char_profile.get("personality_scores", {})
    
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
    
    user_values = [user_scores.get(metric, 0) for metric in PERSONALITY_METRICS]
    char_values = [char_scores.get(metric, 0) for metric in PERSONALITY_METRICS]
    
    num_vars = len(PERSONALITY_METRICS)
    angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
    
    user_values += user_values[:1]
    char_values += char_values[:1]
    angles += angles[:1]
    
    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
    
    ax.plot(angles, user_values, 'o-', linewidth=2, label=username, color='blue')
    ax.fill(angles, user_values, alpha=0.25, color='blue')
    
    ax.plot(angles, char_values, 'o-', linewidth=2, label=char_name, color='red')
    ax.fill(angles, char_values, alpha=0.25, color='red')
    
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metric_labels, fontsize=10)
    ax.set_ylim(0, 10)
    ax.set_yticks([2, 4, 6, 8, 10])
    ax.set_yticklabels(['2', '4', '6', '8', '10'], fontsize=8)
    ax.grid(True)
    
    plt.title(f'{username} vs {char_name} - Personality Match', 
              size=14, fontweight='bold', pad=20)
    plt.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))
    
    filename = f"{output_dir}/{username}_vs_{char_name.replace(' ', '_')}_match.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"Saved radar chart to {filename}")


def create_similarity_bar_chart(username: str, matches: List[Dict], output_dir: str = "charts"):
    """Create bar chart showing similarity scores to all characters."""
    os.makedirs(output_dir, exist_ok=True)
    
    characters = [m["character"] for m in matches]
    scores = [m["cosine_similarity"] for m in matches]
    
    # Sort by score
    sorted_data = sorted(zip(characters, scores), key=lambda x: x[1], reverse=True)
    characters, scores = zip(*sorted_data)
    
    plt.figure(figsize=(12, 6))
    bars = plt.barh(range(len(characters)), scores, color='steelblue')
    plt.yticks(range(len(characters)), characters)
    plt.xlabel('Cosine Similarity Score', fontsize=12)
    plt.title(f'{username} - Similarity to All Characters', fontsize=14, fontweight='bold')
    plt.xlim(0, 1)
    plt.grid(axis='x', alpha=0.3)
    
    # Add value labels on bars
    for i, (bar, score) in enumerate(zip(bars, scores)):
        plt.text(score + 0.01, i, f'{score:.3f}', va='center', fontsize=9)
    
    plt.tight_layout()
    
    filename = f"{output_dir}/{username}_similarity_scores.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"Saved bar chart to {filename}")


def create_heatmap(username: str, user_profile: Dict, matches: List[Dict], 
                  top_n: int = 10, output_dir: str = "charts"):
    """Create heatmap of personality trait differences."""
    os.makedirs(output_dir, exist_ok=True)
    
    # Get top N matches
    top_matches = matches[:top_n]
    
    # Build matrix of differences
    matrix = []
    char_names = []
    
    for match in top_matches:
        char_name = match["character"]
        overlap = match["personality_overlap"]
        char_names.append(char_name)
        
        row = [overlap[metric]["diff"] for metric in PERSONALITY_METRICS]
        matrix.append(row)
    
    matrix = np.array(matrix)
    
    # Create heatmap
    plt.figure(figsize=(12, max(6, len(char_names) * 0.5)))
    metric_labels = [m.replace("_", " ").title() for m in PERSONALITY_METRICS]
    
    sns.heatmap(matrix, 
                xticklabels=metric_labels,
                yticklabels=char_names,
                annot=True, 
                fmt='.1f',
                cmap='YlOrRd',
                cbar_kws={'label': 'Trait Difference'})
    
    plt.title(f'{username} - Personality Trait Differences (Top {top_n} Matches)', 
              fontsize=14, fontweight='bold', pad=20)
    plt.xlabel('Personality Traits', fontsize=12)
    plt.ylabel('Characters', fontsize=12)
    plt.tight_layout()
    
    filename = f"{output_dir}/{username}_trait_differences_heatmap.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"Saved heatmap to {filename}")


def generate_narrative_summary(username: str, match_result: Dict, 
                              user_profile: Dict, character_profiles: Dict) -> str:
    """
    Generate a narrative summary of the match.
    
    Args:
        username: Name of the user
        match_result: Match result dictionary
        user_profile: User profile
        character_profiles: All character profiles
        
    Returns:
        Narrative summary string
    """
    best_char = match_result["best_match"]
    match_score = match_result["match_score"]
    char_profile = character_profiles.get(best_char, {})
    
    user_scores = user_profile.get("personality_scores", {})
    char_scores = char_profile.get("personality_scores", {})
    
    # Find top similar traits
    similarities = match_result.get("key_similarities", [])
    differences = match_result.get("key_differences", [])
    
    narrative = f"Based on your communication style, you're most like {best_char} "
    narrative += f"(similarity score: {match_score:.2f}). "
    
    if similarities:
        narrative += f"You share their {similarities[0].split('(')[0].strip() if similarities else 'personality traits'}"
        if len(similarities) > 1:
            narrative += f" and {similarities[1].split('(')[0].strip()}"
        narrative += ", "
    
    # Add example from justifications if available
    user_justifications = user_profile.get("justifications", {})
    if "humor" in user_justifications:
        example = user_justifications["humor"][:100] + "..." if len(user_justifications["humor"]) > 100 else user_justifications["humor"]
        narrative += f"particularly evident in how you {example.lower()}. "
    
    if differences:
        narrative += f"However, you differ in {differences[0].lower()}"
        if len(differences) > 1:
            narrative += f" and {differences[1].lower()}"
        narrative += "."
    
    return narrative


def generate_all_visualizations(match_results: Dict, user_profiles: Dict, 
                               character_profiles: Dict, output_dir: str = "charts"):
    """Generate all visualizations for all users."""
    logger.info("Generating visualizations...")
    
    for username, match_result in match_results.items():
        user_profile = user_profiles.get(username, {})
        if not user_profile.get("personality_scores"):
            continue
        
        best_char = match_result.get("best_match")
        if not best_char:
            continue
        
        char_profile = character_profiles.get(best_char, {})
        matches = match_result.get("all_matches", [])
        
        try:
            # Radar chart
            create_radar_chart(username, user_profile, best_char, char_profile, output_dir)
            
            # Bar chart
            create_similarity_bar_chart(username, matches, output_dir)
            
            # Heatmap
            create_heatmap(username, user_profile, matches, top_n=10, output_dir=output_dir)
            
        except Exception as e:
            logger.error(f"Error creating visualizations for {username}: {str(e)}")


def generate_all_narratives(match_results: Dict, user_profiles: Dict, 
                            character_profiles: Dict) -> Dict:
    """Generate narrative summaries for all users."""
    narratives = {}
    
    for username, match_result in match_results.items():
        user_profile = user_profiles.get(username, {})
        narrative = generate_narrative_summary(username, match_result, 
                                              user_profile, character_profiles)
        narratives[username] = narrative
    
    return narratives


def main():
    """Main function."""
    user_profiles_file = "user_profiles.json"
    character_profiles_file = "character_profiles.json"
    output_file = "match_results.json"
    narratives_file = "match_narratives.json"
    
    logger.info("Starting character matching...")
    
    # Load profiles
    user_profiles = load_profiles(user_profiles_file)
    character_profiles = load_profiles(character_profiles_file)
    
    # Filter character profiles to only include those with personality scores
    valid_characters = {
        name: profile for name, profile in character_profiles.items()
        if profile.get("personality_scores")
    }
    
    logger.info(f"Found {len(valid_characters)} characters with personality scores")
    
    # Match all users
    match_results = match_all_users(user_profiles, valid_characters)
    
    # Save results
    save_results(match_results, output_file)
    
    # Generate narratives
    narratives = generate_all_narratives(match_results, user_profiles, valid_characters)
    save_results(narratives, narratives_file)
    
    # Generate visualizations
    generate_all_visualizations(match_results, user_profiles, valid_characters)
    
    # Print summary
    logger.info("=" * 60)
    logger.info("Matching Summary:")
    logger.info(f"Users matched: {len(match_results)}")
    logger.info(f"Characters available: {len(valid_characters)}")
    logger.info("=" * 60)
    
    for username, result in match_results.items():
        best_match = result.get("best_match", "N/A")
        score = result.get("match_score", 0)
        logger.info(f"{username}: Best match = {best_match} (score: {score:.3f})")
    
    logger.info("\nCharacter matching complete!")


if __name__ == "__main__":
    main()
