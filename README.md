# Character Analyzer

A Python script that analyzes movie script characters by extracting dialogues and using Azure OpenAI's GPT API to assess personality traits.

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
   - Create a `.env` file in the project directory
   - Add your Azure OpenAI configuration to `.env`:
   ```
   AZURE_OPENAI_ENDPOINT=https://your-resource-name.openai.azure.com/
   AZURE_OPENAI_APIKEY=your_azure_api_key_here
   AZURE_OPENAI_MODEL=gpt-5-nano
   AZURE_OPENAI_API_VERSION=2024-12-01-preview
   ```

## Usage

1. Place your movie script file as `Script.txt` in the same directory
2. Run the script:
```bash
python character_analyzer.py
```

3. Results will be saved to `character_profiles.json`

## Script Format

The script parser expects a standard movie script format where:
- Character names are typically in uppercase
- Character names may be followed by a colon
- Dialogue follows character names
- Parentheticals and stage directions are in parentheses or brackets

## Output Format

The output JSON file contains:
- Character names as keys
- For each character:
  - `dialogues`: List of all dialogue blocks with context
  - `personality_scores`: Scores (0-10) for 8 personality metrics
  - `justifications`: Explanations with dialogue examples for each score

## Personality Metrics

1. **Humor/Sarcasm** - Use of humor, wit, or sarcasm
2. **Logic/Rationality** - Logical and analytical thinking
3. **Optimism** - Positive outlook and optimism
4. **Rebelliousness** - Challenge to authority or norms
5. **Emotional Expression** - Emotional openness and expression
6. **Confidence** - Self-assurance and confidence
7. **Verbosity** - Talkativeness and wordiness
8. **Formality** - Formality level of speech
