"""
Extract screenplay text from PDF file.

This script extracts the screenplay content from the 3_Idiots.pdf file
and saves it as Script.txt for use by the character analyzer.
"""

import re
import logging
from typing import List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    import pdfplumber
except ImportError:
    logger.error("pdfplumber not installed. Installing...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pdfplumber"])
    import pdfplumber


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extract all text from PDF file.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Extracted text as a string
    """
    try:
        logger.info(f"Extracting text from {pdf_path}...")
        full_text = []
        
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            logger.info(f"PDF has {total_pages} pages")
            
            for i, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    full_text.append(text)
                if i % 50 == 0:
                    logger.info(f"Processed {i}/{total_pages} pages")
        
        extracted_text = "\n".join(full_text)
        logger.info(f"Extracted {len(extracted_text)} characters of text")
        return extracted_text
        
    except Exception as e:
        logger.error(f"Error extracting PDF: {str(e)}")
        raise


def find_screenplay_start(text: str) -> int:
    """
    Find where the actual screenplay content begins.
    
    The screenplay starts with scene markers like "INT." or "EXT."
    
    Args:
        text: Full extracted text from PDF
        
    Returns:
        Index where screenplay content starts
    """
    lines = text.split('\n')
    
    # Look for scene markers - these are the most reliable indicators
    scene_markers = [r"^EXT\.", r"^INT\.", r"SCENE\s+1", r"FADE IN"]
    
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        line_upper = line_stripped.upper()
        
        # Check for scene indicators
        for marker in scene_markers:
            if re.search(marker, line_upper):
                logger.info(f"Found screenplay start at line {i} with marker: {line_stripped[:50]}")
                return i
    
    # Fallback: look for "The Original Screenplay" and then search for first scene after it
    screenplay_section_start = None
    for i, line in enumerate(lines):
        if "THE ORIGINAL SCREENPLAY" in line.upper() and screenplay_section_start is None:
            screenplay_section_start = i
            logger.info(f"Found 'The Original Screenplay' marker at line {i}")
    
    if screenplay_section_start:
        # Look for first scene or character dialogue after this
        for i in range(screenplay_section_start, min(screenplay_section_start + 500, len(lines))):
            line_upper = lines[i].strip().upper()
            # Skip empty lines
            if not line_upper or len(line_upper) < 3:
                continue
            # Look for scene indicators
            for marker in scene_markers:
                if re.search(marker, line_upper):
                    logger.info(f"Found screenplay content start at line {i}")
                    return i
    
    logger.warning("Could not find clear screenplay start, using beginning of text")
    return 0


def find_screenplay_end(text: str, start_index: int) -> int:
    """
    Find where the screenplay content ends.
    
    The screenplay ends before appendices, filmography, etc.
    
    Args:
        text: Full extracted text
        start_index: Index where screenplay starts
        
    Returns:
        Index where screenplay content ends
    """
    lines = text.split('\n')
    end_markers = [
        "THE METHOD IN THE MADNESS",
        "THINGS OF BEAUTY",
        "CASTING A SPELL",
        "OPENING CREDITS",
        "END CREDITS",
        "FILMOGRAPHY",
        "ACKNOWLEDGEMENTS",
    ]
    
    # Search from start_index onwards
    for i in range(start_index + 100, len(lines)):  # Skip at least 100 lines after start
        line_stripped = lines[i].strip()
        line_upper = line_stripped.upper()
        
        # Check if line matches end markers (must be a significant match, not partial)
        for marker in end_markers:
            if marker in line_upper and len(line_stripped) < 100:  # Likely a header
                # Look back a few lines to confirm we're past screenplay content
                lookback_start = max(start_index, i - 50)
                screenplay_text_check = ' '.join(lines[lookback_start:i])
                if any(word in screenplay_text_check.upper() for word in ["DIRECTOR", "FARHAN", "RAJU", "RANCHO"]):
                    logger.info(f"Found screenplay end marker '{marker}' at line {i}")
                    return i
    
    logger.info("No end marker found, using end of text")
    return len(lines)


def clean_screenplay_text(text: str) -> str:
    """
    Clean up extracted screenplay text.
    
    Removes page numbers, headers, footers, and other PDF artifacts.
    
    Args:
        text: Raw extracted text
        
    Returns:
        Cleaned text
    """
    lines = text.split('\n')
    cleaned_lines = []
    
    for line in lines:
        stripped = line.strip()
        
        # Skip page numbers (usually just numbers)
        if stripped.isdigit() and len(stripped) <= 4:
            continue
        
        # Skip very short lines that are likely artifacts
        if len(stripped) <= 1:
            cleaned_lines.append('')  # Preserve blank lines
            continue
        
        # Remove common PDF artifacts
        if any(artifact in stripped for artifact in ['^[]', '^{}', '[ ]']):
            continue
        
        cleaned_lines.append(line)
    
    # Join lines and clean up multiple blank lines
    cleaned_text = '\n'.join(cleaned_lines)
    cleaned_text = re.sub(r'\n{4,}', '\n\n\n', cleaned_text)  # Max 3 consecutive newlines
    
    return cleaned_text


def extract_screenplay(pdf_path: str, output_path: str = "Script.txt"):
    """
    Extract screenplay from PDF and save to text file.
    
    Args:
        pdf_path: Path to PDF file
        output_path: Path to save extracted screenplay text
    """
    logger.info(f"Starting screenplay extraction from {pdf_path}")
    
    # Extract all text
    full_text = extract_text_from_pdf(pdf_path)
    
    # Find screenplay boundaries
    start_index = find_screenplay_start(full_text)
    end_index = find_screenplay_end(full_text, start_index)
    
    lines = full_text.split('\n')
    screenplay_lines = lines[start_index:end_index]
    screenplay_text = '\n'.join(screenplay_lines)
    
    # Clean the text
    cleaned_text = clean_screenplay_text(screenplay_text)
    
    # Save to file
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(cleaned_text)
        logger.info(f"Screenplay saved to {output_path}")
        logger.info(f"Extracted {len(cleaned_text)} characters, {len(cleaned_text.splitlines())} lines")
    except Exception as e:
        logger.error(f"Error saving screenplay: {str(e)}")
        raise


def main():
    """Main function."""
    pdf_path = "3_Idiots.pdf"
    output_path = "Script.txt"
    
    extract_screenplay(pdf_path, output_path)
    logger.info("Extraction complete!")


if __name__ == "__main__":
    main()
