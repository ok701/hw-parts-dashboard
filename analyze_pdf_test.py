"""PDF 분석 테스트 스크립트.

`data/raw/switching_devices`의 첫 번째 PDF를 Gemini API에 업로드하고
모델에게 문서 제목과 간단 요약을 JSON 형태로 요청해 출력합니다.
"""

import os
from dotenv import load_dotenv


def test_pdf_analysis():
    # 1. 환경변수 및 클라이언트 설정
    load_dotenv(".env.local")
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key or api_key == "your_api_key_here":
        print("[Error] GEMINI_API_KEY가 설정되지 않았습니다.")
        return

    try:
        from google import genai
        from google.genai import types
    except Exception:
        print("[Error] google-genai SDK (google.genai) not installed or import failed. Skipping live PDF analysis.")
        return

    client = genai.Client(api_key=api_key)
    
    # 2. PDF 파일 선택 (첫 번째 파일 하나만 선택)
    pdf_dir = os.path.join("data", "raw", "switching_devices")
    try:
        files = [f for f in os.listdir(pdf_dir) if f.endswith('.pdf')]
        if not files:
            print(f"[Error] {pdf_dir} 폴더에 PDF 파일이 없습니다.")
            return
        
        target_pdf = os.path.join(pdf_dir, files[0])
        print(f"[Info] 타겟 PDF: {target_pdf}\n")
    except Exception as e:
        print(f"[Error] 폴더를 읽는 중 오류가 발생했습니다: {e}")
        return

    try:
        # 3. PDF 파일을 Gemini API로 업로드
        print("[Info] PDF 파일을 Gemini API로 업로드 중입니다 (용량에 따라 시간이 걸릴 수 있습니다)...")
        uploaded_file = client.files.upload(file=target_pdf)
        print(f"[Success] 업로드 완료! (File URI: {uploaded_file.uri})\n")
        
        # 4. 분석 요청 (JSON 형식 강제)
        print("[Info] 분석을 요청하는 중입니다...")
        prompt = """
        제공된 PDF 문서를 읽고, 문서의 제목(document_title)과 간단한 요약(summary)을 작성해주세요.
        응답은 반드시 아래의 JSON 형식으로만 출력해야 하며, 마크다운 코드 블록(```json 등)이나 다른 설명은 포함하지 마세요.

        {
          "document_title": "문서 제목",
          "summary": "문서에 대한 1~2문장의 간단한 요약"
        }
        """
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                uploaded_file,
                prompt
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            ),
        )
        
        # 5. 결과 출력
        print("\n=== Gemini 분석 결과 ===")
        print(response.text.strip())
        print("===========================\n")
        
        # 6. 업로드된 파일 삭제 (정리)
        client.files.delete(name=uploaded_file.name)
        print("[Info] 업로드된 임시 파일을 삭제했습니다.")
        
    except Exception as e:
        print(f"\n[Error] 분석 중 오류 발생: {e}")

if __name__ == "__main__":
    test_pdf_analysis()
