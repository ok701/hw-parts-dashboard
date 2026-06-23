"""Gemini API 연결 테스트 스크립트.

.env.local에서 GEMINI_API_KEY를 불러와 google-genai SDK로 간단한 프롬프트를 전송해
응답을 출력하여 API 키 및 연결 상태를 확인합니다.
"""

import os
from dotenv import load_dotenv

def test_gemini_connection():
    # 1. Load environment variables from .env.local
    load_dotenv(".env.local")
    
    # 2. Get API key
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_api_key_here":
        print("[Error] GEMINI_API_KEY is not set in .env.local.")
        print("Please issue a real API key and put it in the .env.local file.")
        return

    try:
        # 3. Import and setup Gemini API using the google-genai SDK
        try:
            from google import genai
        except Exception:
            print("[Error] google-genai SDK (google.genai) not installed or import failed. Skipping live API test.")
            return

        client = genai.Client(api_key=api_key)

        print("[Info] Initializing Gemini model...")

        # 4. Send test prompt
        prompt = "hello"
        print(f"Sending prompt: '{prompt}'\n")

        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )

        # 5. Print result
        print("=== Gemini Response ===")
        print(response.text.strip())
        print("=======================")
        print("\n[Success] API connection test successful!")

    except Exception as e:
        print(f"\n[Error] Exception occurred during API test: {e}")

if __name__ == "__main__":
    test_gemini_connection()
