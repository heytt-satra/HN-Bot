import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from logger import logger
from config import config

class AISummarizer:
    def __init__(self):
        genai.configure(api_key=config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel('gemini-2.0-flash')
        self.generation_config = genai.GenerationConfig(
            max_output_tokens=1000,
            temperature=0.3,
        )

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_fixed(5),
        retry=retry_if_exception_type(Exception),
        reraise=False
    )
    def summarize(self, text: str, title: str = "") -> str:
        """
        Summarize HN discussion/context using Gemini 2.0 Flash.
        Returns optimized summary for WhatsApp.
        """
        if not text:
            return "No content available to summarize."

        prompt = f"""
        You are a tech news editor for WhatsApp. The user wants to know what this Hacker News story is about based on the discussion/text.
        
        Story Title: {title}
        
        Context (Story Text + Top Comments):
        {text}
        
        Task: Write a summary of the DISCUSSION and KEY INSIGHTS from the comments.
        Format:
        **HEADLINE** (The title, or a better one if misleading)
        **WHAT'S THE BUZZ** (2 sentences: What is the core topic/debate?)
        **KEY INSIGHTS**:
        • Insight 1 (from comments/text)
        • Insight 2
        • Insight 3
        **SENTIMENT** (1 sentence: positive/skeptical/technical?)

        Total under 900 characters. No fluff.
        """

        try:
            logger.info("Generating summary with Gemini")
            response = self.model.generate_content(
                prompt,
                generation_config=self.generation_config,
                request_options={"timeout": 15}
            )
            
            summary = response.text.strip()
            
            # Basic cleanup
            summary = summary.replace("```", "").replace("**HEADLINE**", "*HEADLINE*")
            
            logger.info(f"Summary generated successfully ({len(summary)} chars)")
            return summary

        except Exception as e:
            logger.error(f"Gemini summarization failed: {e}")
            # Fallback
            return self._get_fallback_summary(text)

    def _get_fallback_summary(self, text: str) -> str:
        """Simple truncate fallback if AI fails."""
        logger.warning("Using fallback summary")
        # take first 500 chars
        snippet = text[:500].rsplit(' ', 1)[0]
        return f"{snippet}...\n\n[AI Summarization Unavailable - Read Full Article]"

# Global instance
ai_summarizer = AISummarizer()
