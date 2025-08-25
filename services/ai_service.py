# services/ai_service.py
from typing import Optional
from openai import OpenAI
import google.generativeai as genai
from config import OPENAI_API_KEY, GEMINI_API_KEY, DEEPSEEK_API_KEY
from dotenv import load_dotenv
import traceback
import os

# Load environment variables
load_dotenv()

# Init OpenAI client
openai_client: Optional[OpenAI] = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# Init Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# Init DeepSeek
deepseek_client: Optional[OpenAI] = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com"
) if DEEPSEEK_API_KEY else None


def _try_openai(prompt: str) -> (Optional[str], Optional[str]):
    if not openai_client:
        return None, "OpenAI API key not set"
    try:
        resp = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.3,
            max_tokens=500,
            messages=[
                {"role": "system", "content": "You are an expert brand analyst who writes crisp, insight-rich summaries."},
                {"role": "user", "content": prompt}
            ]
        )
        return resp.choices[0].message.content, None
    except Exception as e:
        return None, f"OpenAI error: {e}"


def _try_gemini(prompt: str) -> (Optional[str], Optional[str]):
    if not GEMINI_API_KEY:
        return None, "Gemini API key not set"
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        r = model.generate_content(prompt)
        text = getattr(r, "text", None) or (r.candidates[0].content.parts[0].text if getattr(r, "candidates", None) else None)
        return text, None
    except Exception as e:
        return None, f"Gemini error: {e}"


def _try_deepseek(prompt: str) -> (Optional[str], Optional[str]):
    if not deepseek_client:
        return None, "DeepSeek API key not set"
    try:
        r = deepseek_client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500
        )
        return r.choices[0].message.content, None
    except Exception as e:
        return None, f"DeepSeek error: {e}"


def generate_text(prompt: str) -> str:
    """
    Multi-provider fallback with detailed error reporting.
    Returns either AI output or full error message if all fail.
    """
    errors = []
    for fn in (_try_openai, _try_gemini, _try_deepseek):
        out, err = fn(prompt)
        if out and out.strip():
            return out.strip()
        if err:
            errors.append(err)

    # All providers failed — return detailed error message
    error_report = "❌ All AI providers failed:\n" + "\n".join(errors)
    print(error_report)
    return error_report


def summarize_posts_to_trends(text_block: str) -> str:
    """
    Summarize a block of social posts into trends, actions, and TL;DR.
    """
    prompt = (
        "Summarize the following recent social posts into:\n"
        "1) 4–6 bullet trend insights (crisp, evidence-based)\n"
        "2) 3 actionable recommendations for the brand team\n"
        "3) One-line TL;DR\n\n"
        f"Posts:\n{text_block}\n\n"
        "Format:\n- Trends:\n- Actions:\n- TL;DR:"
    )
    return generate_text(prompt)
