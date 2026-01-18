"""
WhatsApp Chat Parser

This script parses WhatsApp chat export files and:
1. Extracts messages with timestamps and usernames
2. Aggregates messages per user
3. Cleans text data for analysis
4. Generates statistics and exports JSON files
"""

import os
import re
import json
import logging
from datetime import datetime
from typing import Dict, List, Tuple
from collections import defaultdict, Counter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class WhatsAppParser:
    """Parses WhatsApp chat export files."""
    
    # WhatsApp message pattern: "[DD/MM/YY, HH:MM:SS AM/PM] Username: Message"
    MESSAGE_PATTERN = re.compile(
        r'^\[(\d{1,2}/\d{1,2}/\d{2,4}),\s*(\d{1,2}:\d{2}:\d{2})\s*(AM|PM)\]\s*([^:]+):\s*(.+)$',
        re.MULTILINE
    )
    
    # System message patterns (to filter out)
    SYSTEM_PATTERNS = [
        r'^.*joined$',
        r'^.*left$',
        r'^.*added.*$',
        r'^.*removed.*$',
        r'^.*created.*group.*$',
        r'^.*changed.*$',
        r'^.*Media omitted$',
        r'^.*This message was deleted$',
        r'^.*You deleted this message$',
        r'^.*<Media omitted>$',
        r'^.*image omitted$',
        r'^.*video omitted$',
        r'^.*audio omitted$',
        r'^.*document omitted$',
    ]
    
    # Common filler phrases to remove
    FILLER_PHRASES = [
        r'\bgood morning\b',
        r'\bgood night\b',
        r'\bgm\b',
        r'\bgn\b',
        r'\bok\b',
        r'\bokay\b',
        r'\bhmm\b',
        r'\bhaha\b',
        r'\blol\b',
        r'\blmao\b',
        r'\byeah\b',
        r'\byep\b',
        r'\bnope\b',
        r'\bthanks\b',
        r'\bthank you\b',
        r'\bty\b',
        r'\bwelcome\b',
        r'\bwc\b',
        r'\bhi\b',
        r'\bhey\b',
        r'\bhello\b',
        r'\bbye\b',
        r'\bgoodbye\b',
        r'\bsee you\b',
        r'\bcya\b',
    ]
    
    # URL pattern
    URL_PATTERN = re.compile(
        r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
    )
    
    # Emoji pattern (basic - covers most common emojis)
    EMOJI_PATTERN = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "]+",
        flags=re.UNICODE
    )
    
    def __init__(self, chat_file: str):
        """
        Initialize parser.
        
        Args:
            chat_file: Path to WhatsApp chat export file
        """
        self.chat_file = chat_file
        self.messages = []
        self.user_data = defaultdict(lambda: {
            'messages': [],
            'timestamps': [],
            'raw_text': ''
        })
        
    def parse_file(self) -> List[Dict]:
        """
        Parse the WhatsApp chat file.
        
        Returns:
            List of message dictionaries with timestamp, username, and content
        """
        try:
            with open(self.chat_file, 'r', encoding='utf-8') as file:
                content = file.read()
            
            logger.info(f"Successfully read {len(content)} characters from {self.chat_file}")
            
            # Split content into lines for multiline message handling
            lines = content.split('\n')
            
            current_message = None
            current_lines = []
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Try to match message pattern
                match = self.MESSAGE_PATTERN.match(line)
                
                if match:
                    # Save previous message if exists
                    if current_message:
                        current_message['content'] = '\n'.join(current_lines)
                        if not self._is_system_message(current_message['content']):
                            self.messages.append(current_message)
                            self._add_to_user_data(current_message)
                    
                    # Start new message
                    date_str, time_str, am_pm, username, message = match.groups()
                    current_message = {
                        'timestamp': self._parse_timestamp(date_str, time_str, am_pm),
                        'date_str': date_str,
                        'time_str': f"{time_str} {am_pm}",
                        'username': username.strip(),
                        'content': message
                    }
                    current_lines = [message]
                else:
                    # Continuation of previous message (multiline)
                    if current_message:
                        current_lines.append(line)
                    else:
                        # Orphaned line - might be continuation from previous parse
                        logger.debug(f"Orphaned line (no current message): {line[:50]}")
            
            # Don't forget the last message
            if current_message:
                current_message['content'] = '\n'.join(current_lines)
                if not self._is_system_message(current_message['content']):
                    self.messages.append(current_message)
                    self._add_to_user_data(current_message)
            
            logger.info(f"Parsed {len(self.messages)} messages from {len(self.user_data)} users")
            return self.messages
            
        except FileNotFoundError:
            logger.error(f"Chat file not found: {self.chat_file}")
            raise
        except Exception as e:
            logger.error(f"Error parsing file: {str(e)}")
            raise
    
    def _parse_timestamp(self, date_str: str, time_str: str, am_pm: str = None) -> datetime:
        """
        Parse timestamp from date and time strings.
        
        Args:
            date_str: Date string (DD/MM/YY or DD/MM/YYYY)
            time_str: Time string (HH:MM:SS)
            am_pm: AM or PM indicator
            
        Returns:
            datetime object
        """
        try:
            # Handle different date formats
            date_parts = date_str.split('/')
            if len(date_parts) == 3:
                day, month, year = date_parts
                year = int(year)
                # Handle 2-digit years
                if year < 100:
                    year += 2000 if year < 50 else 1900
                
                time_parts = time_str.split(':')
                hour = int(time_parts[0])
                minute = int(time_parts[1])
                second = int(time_parts[2]) if len(time_parts) > 2 else 0
                
                # Handle AM/PM
                if am_pm:
                    if am_pm.upper() == 'PM' and hour != 12:
                        hour += 12
                    elif am_pm.upper() == 'AM' and hour == 12:
                        hour = 0
                
                return datetime(year, int(month), int(day), hour, minute, second)
        except Exception as e:
            logger.warning(f"Could not parse timestamp '{date_str} {time_str} {am_pm}': {str(e)}")
            return datetime.now()
    
    def _is_system_message(self, content: str) -> bool:
        """
        Check if message is a system message.
        
        Args:
            content: Message content
            
        Returns:
            True if system message, False otherwise
        """
        content_lower = content.lower().strip()
        for pattern in self.SYSTEM_PATTERNS:
            if re.match(pattern, content_lower, re.IGNORECASE):
                return True
        return False
    
    def _add_to_user_data(self, message: Dict):
        """Add message to user data aggregation."""
        username = message['username']
        content = message['content']
        
        self.user_data[username]['messages'].append(content)
        self.user_data[username]['timestamps'].append(message['timestamp'])
        self.user_data[username]['raw_text'] += ' ' + content
    
    def aggregate_user_messages(self) -> Dict:
        """
        Aggregate messages per user.
        
        Returns:
            Dictionary with user data
        """
        aggregated = {}
        
        for username, data in self.user_data.items():
            aggregated[username] = {
                'messages': data['messages'],
                'total_count': len(data['messages']),
                'raw_text': data['raw_text'].strip()
            }
        
        logger.info(f"Aggregated messages for {len(aggregated)} users")
        return aggregated
    
    def clean_text(self, text: str) -> str:
        """
        Clean text by removing fillers, URLs, WhatsApp artifacts, etc.
        
        Args:
            text: Raw text to clean
            
        Returns:
            Cleaned text
        """
        cleaned = text
        
        # Remove WhatsApp timestamp/username patterns first: [DD/MM/YY, HH:MM:SS AM/PM] Username: ...
        whatsapp_pattern = re.compile(
            r'\[?\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM)\]\s*[^:]+:\s*',
            re.IGNORECASE
        )
        cleaned = whatsapp_pattern.sub('', cleaned)
        
        # Remove "POLL:" and "OPTION:" artifacts but keep the content
        cleaned = re.sub(r'POLL:\s*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'OPTION:\s*', '', cleaned, flags=re.IGNORECASE)
        
        # Remove special WhatsApp markers
        cleaned = re.sub(r'[\u200E\u200F]', '', cleaned)  # Remove left-to-right/right-to-left marks
        
        # Remove URLs
        cleaned = self.URL_PATTERN.sub('', cleaned)
        
        # Remove emojis (optional - comment out if you want to keep them)
        cleaned = self.EMOJI_PATTERN.sub('', cleaned)
        
        # Remove filler phrases
        for filler in self.FILLER_PHRASES:
            cleaned = re.sub(filler, '', cleaned, flags=re.IGNORECASE)
        
        # Remove repeated punctuation (!!! -> !, ??? -> ?)
        cleaned = re.sub(r'!{2,}', '!', cleaned)
        cleaned = re.sub(r'\?{2,}', '?', cleaned)
        cleaned = re.sub(r'\.{3,}', '...', cleaned)
        
        # Remove extra whitespace
        cleaned = re.sub(r'\s+', ' ', cleaned)
        
        # Remove leading/trailing whitespace
        cleaned = cleaned.strip()
        
        return cleaned
    
    def clean_user_messages(self, user_data: Dict) -> Dict:
        """
        Clean messages for all users.
        
        Args:
            user_data: Raw user data dictionary
            
        Returns:
            Cleaned user data dictionary
        """
        cleaned_data = {}
        
        for username, data in user_data.items():
            cleaned_messages = []
            
            for message in data['messages']:
                # Skip very short messages (< 3 words)
                words = message.split()
                if len(words) < 3:
                    continue
                
                # Skip messages that are purely reactions (only emojis/symbols)
                if re.match(r'^[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF!?]+$', message):
                    continue
                
                cleaned_msg = self.clean_text(message)
                
                # Only add if message has meaningful content after cleaning
                if cleaned_msg and len(cleaned_msg.split()) >= 2:
                    cleaned_messages.append(cleaned_msg)
            
            if cleaned_messages:
                cleaned_data[username] = {
                    'messages': cleaned_messages,
                    'total_count': len(cleaned_messages),
                    'raw_text': ' '.join(cleaned_messages)
                }
        
        logger.info(f"Cleaned messages for {len(cleaned_data)} users")
        return cleaned_data
    
    def calculate_statistics(self, user_data: Dict) -> Dict:
        """
        Calculate statistics for each user.
        
        Args:
            user_data: User data dictionary
            
        Returns:
            Dictionary with statistics
        """
        stats = {}
        
        for username, data in user_data.items():
            messages = data['messages']
            timestamps = self.user_data[username]['timestamps']
            
            # Message count
            message_count = len(messages)
            
            # Average message length
            if messages:
                avg_length = sum(len(msg) for msg in messages) / len(messages)
            else:
                avg_length = 0
            
            # Active hours pattern
            hours = [ts.hour for ts in timestamps if ts]
            hour_distribution = Counter(hours)
            most_active_hour = hour_distribution.most_common(1)[0][0] if hour_distribution else None
            
            # Active days pattern
            days = [ts.weekday() for ts in timestamps if ts]  # 0=Monday, 6=Sunday
            day_distribution = Counter(days)
            most_active_day = day_distribution.most_common(1)[0][0] if day_distribution else None
            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            
            # Most common words
            all_words = []
            for msg in messages:
                words = re.findall(r'\b[a-zA-Z]{3,}\b', msg.lower())
                all_words.extend(words)
            word_freq = Counter(all_words)
            top_words = [word for word, count in word_freq.most_common(10)]
            
            stats[username] = {
                'message_count': message_count,
                'average_message_length': round(avg_length, 2),
                'most_active_hour': most_active_hour,
                'most_active_day': day_names[most_active_day] if most_active_day is not None else None,
                'hour_distribution': dict(hour_distribution),
                'day_distribution': {day_names[k]: v for k, v in day_distribution.items()},
                'top_words': top_words
            }
        
        return stats


def save_json(data: Dict, filename: str):
    """Save data to JSON file."""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        logger.info(f"Saved data to {filename}")
    except Exception as e:
        logger.error(f"Error saving {filename}: {str(e)}")
        raise


def main():
    """Main function."""
    chat_file = "movie_chat.txt"
    raw_output = "user_messages_raw.json"
    cleaned_output = "user_messages_cleaned.json"
    stats_output = "user_statistics.json"
    
    logger.info("Starting WhatsApp chat parsing...")
    
    # Parse chat file
    parser = WhatsAppParser(chat_file)
    messages = parser.parse_file()
    
    if not messages:
        logger.warning("No messages found in chat file!")
        return
    
    # Aggregate messages per user
    raw_user_data = parser.aggregate_user_messages()
    
    # Save raw data
    save_json(raw_user_data, raw_output)
    
    # Clean messages
    cleaned_user_data = parser.clean_user_messages(raw_user_data)
    
    # Save cleaned data
    save_json(cleaned_user_data, cleaned_output)
    
    # Calculate statistics
    statistics = parser.calculate_statistics(cleaned_user_data)
    
    # Save statistics
    save_json(statistics, stats_output)
    
    # Print summary
    logger.info("=" * 60)
    logger.info("Parsing Summary:")
    logger.info(f"Total messages parsed: {len(messages)}")
    logger.info(f"Total users: {len(raw_user_data)}")
    logger.info(f"Users with cleaned messages: {len(cleaned_user_data)}")
    logger.info("=" * 60)
    
    for username, stats in statistics.items():
        logger.info(f"\n{username}:")
        logger.info(f"  Messages: {stats['message_count']}")
        logger.info(f"  Avg length: {stats['average_message_length']} chars")
        logger.info(f"  Most active hour: {stats['most_active_hour']}:00")
        logger.info(f"  Most active day: {stats['most_active_day']}")
        logger.info(f"  Top words: {', '.join(stats['top_words'][:5])}")
    
    logger.info("\nParsing complete!")


if __name__ == "__main__":
    main()
