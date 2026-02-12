"""
Story relevance filter using keyword scoring.
Loads keywords from keywords.json and scores stories to determine relevance.
"""
import json
import os
import re
from urllib.parse import urlparse
from typing import Dict, Any, Tuple

from logger import logger

# Load keywords from JSON file
KEYWORDS_PATH = os.path.join(os.path.dirname(__file__), 'keywords.json')

def _load_keywords() -> Dict:
    """Load keywords from JSON file."""
    try:
        with open(KEYWORDS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load keywords.json: {e}")
        return {}

# Load once at module level
_keywords_data = _load_keywords()


def extract_domain(url: str) -> str:
    """Extract the base domain from a URL."""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        # Remove www. prefix
        if domain.startswith('www.'):
            domain = domain[4:]
        return domain
    except Exception:
        return ""


def _count_keyword_matches(text: str, keywords: list) -> int:
    """Count how many keywords from a list appear in the text (case-insensitive)."""
    text_lower = text.lower()
    count = 0
    for keyword in keywords:
        # Use word boundary matching for short keywords (2-3 chars) to avoid false positives
        kw_lower = keyword.lower()
        if len(kw_lower) <= 3:
            # Word boundary match for short keywords like "AI", "ML", "VC", "UI", "UX"
            pattern = r'\b' + re.escape(kw_lower) + r'\b'
            if re.search(pattern, text_lower):
                count += 1
        else:
            if kw_lower in text_lower:
                count += 1
    return count


def calculate_relevance_score(title: str, url: str = "", hn_score: int = 0) -> Tuple[int, str]:
    """
    Calculate a relevance score for a story.
    
    Returns:
        Tuple of (score: int, reason: str)
    """
    if not _keywords_data:
        logger.warning("No keywords data loaded, allowing all stories")
        return (10, "no_filter_data")

    score = 0
    reasons = []
    rules = _keywords_data.get('scoring_rules', {})
    title_match_score = rules.get('title_match_score', 3)
    neg_penalty = rules.get('negative_keyword_penalty', -10)
    domain_bonus = rules.get('trusted_domain_bonus', 5)
    hn_bonus = rules.get('high_hn_score_bonus', 2)
    hn_threshold = rules.get('high_hn_score_threshold', 300)

    # 1. Check negative keywords FIRST (instant disqualifier)
    negative_keywords = _keywords_data.get('negative_keywords', [])
    neg_matches = _count_keyword_matches(title, negative_keywords)
    if neg_matches > 0:
        score += neg_penalty
        reasons.append(f"negative_keyword({neg_matches})")

    # 2. Check positive keyword categories
    positive_cats = _keywords_data.get('positive_keywords', {})
    matched_categories = []
    for category, keywords in positive_cats.items():
        if _count_keyword_matches(title, keywords) > 0:
            score += title_match_score
            matched_categories.append(category)

    if matched_categories:
        reasons.append(f"title_match({','.join(matched_categories)})")

    # 3. Trusted domain bonus
    if url:
        domain = extract_domain(url)
        trusted_domains = _keywords_data.get('trusted_domains', [])
        for td in trusted_domains:
            if td in domain or domain in td:
                score += domain_bonus
                reasons.append(f"trusted_domain({domain})")
                break

    # 4. High HN score bonus
    if hn_score >= hn_threshold:
        score += hn_bonus
        reasons.append(f"high_score({hn_score})")

    reason_str = " | ".join(reasons) if reasons else "no_matches"
    return (score, reason_str)


def is_story_relevant(story: Dict[str, Any]) -> Tuple[bool, int, str]:
    """
    Determine if a story is relevant based on keyword scoring.
    
    Args:
        story: HN story details dict with 'title', 'url', 'score', 'type' keys.
        
    Returns:
        Tuple of (is_relevant: bool, score: int, reason: str)
    """
    title = story.get('title', '')
    url = story.get('url', '')
    hn_score = story.get('score', 0)
    story_type = story.get('type', 'story')

    # Special case: Show HN always included
    if title.lower().startswith('show hn'):
        return (True, 99, "show_hn_always_include")

    # Special case: Job posts excluded (unless title matches AI/SaaS + hiring)
    if story_type == 'job':
        title_lower = title.lower()
        if ('hiring' in title_lower or 'hire' in title_lower) and \
           ('ai' in title_lower or 'saas' in title_lower or 'ml' in title_lower):
            return (True, 10, "job_with_ai_saas")
        return (False, 0, "job_post_excluded")

    # Calculate score
    score, reason = calculate_relevance_score(title, url, hn_score)
    
    threshold = _keywords_data.get('scoring_rules', {}).get('minimum_threshold', 3)
    is_relevant = score >= threshold

    return (is_relevant, score, reason)


def reload_keywords():
    """Reload keywords from disk (useful if keywords.json is updated at runtime)."""
    global _keywords_data
    _keywords_data = _load_keywords()
    logger.info("Keywords reloaded from disk")
