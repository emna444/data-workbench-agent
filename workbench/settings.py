import os

from dotenv import load_dotenv
from google import genai

load_dotenv()


def gemini_key():
    return os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")


def gemini_client():
    key = gemini_key()
    if not key:
        raise ValueError("Configure GOOGLE_API_KEY ou GEMINI_API_KEY dans le fichier .env.")
    return genai.Client(api_key=key)
