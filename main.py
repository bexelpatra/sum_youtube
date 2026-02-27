"""
YouTube 자동 요약 봇 - 단독 실행 스크립트
==========================================
n8n 없이 CLI에서 직접 실행할 수 있는 통합 스크립트입니다.

사용법:
  python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
  python main.py VIDEO_ID

환경변수:
  OPENAI_API_KEY  - OpenAI API 키 (필수)
"""

import re
import sys
import json
import os

try:
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import (
        TranscriptsDisabled,
        NoTranscriptFound,
        VideoUnavailable,
        NoTranscriptAvailable,
    )
except ImportError:
    print("[오류] youtube-transcript-api가 설치되지 않았습니다.")
    print("       pip install youtube-transcript-api")
    sys.exit(1)

try:
    import openai
except ImportError:
    print("[오류] openai 패키지가 설치되지 않았습니다.")
    print("       pip install openai")
    sys.exit(1)


# ── 1단계: URL 파싱 ───────────────────────────────────────────
def parse_video_id(raw_input: str) -> str | None:
    """다양한 YouTube URL 형식에서 video_id를 추출한다."""
    patterns = [
        r"(?:youtube\.com/watch\?.*v=)([a-zA-Z0-9_-]{11})",
        r"(?:youtu\.be/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/shorts/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/embed/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/live/)([a-zA-Z0-9_-]{11})",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw_input)
        if match:
            return match.group(1)

    if re.fullmatch(r"[a-zA-Z0-9_-]{11}", raw_input):
        return raw_input

    return None


# ── 2단계: 자막 추출 ──────────────────────────────────────────
def extract_subtitle(video_id: str) -> dict:
    """YouTube 자막을 추출한다. 한국어 우선, 영어 번역 폴백."""
    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        transcript = None

        # 한국어 수동 자막
        try:
            transcript = transcript_list.find_transcript(["ko"])
        except NoTranscriptFound:
            pass

        # 한국어 자동생성 자막
        if transcript is None:
            try:
                transcript = transcript_list.find_generated_transcript(["ko"])
            except NoTranscriptFound:
                pass

        # 영어 → 한국어 번역
        if transcript is None:
            try:
                en_transcript = transcript_list.find_transcript(["en"])
                transcript = en_transcript.translate("ko")
            except (NoTranscriptFound, Exception):
                pass

        if transcript is None:
            return {"success": False, "error": "한국어 자막을 찾을 수 없습니다."}

        fetched = transcript.fetch()
        full_text = " ".join(entry["text"] for entry in fetched)

        return {
            "success": True,
            "text": full_text,
            "language": transcript.language_code,
            "is_generated": transcript.is_generated,
            "segment_count": len(fetched),
        }

    except TranscriptsDisabled:
        return {"success": False, "error": "자막 기능이 비활성화된 영상입니다."}
    except VideoUnavailable:
        return {"success": False, "error": "영상을 찾을 수 없습니다."}
    except NoTranscriptAvailable:
        return {"success": False, "error": "사용 가능한 자막이 없습니다."}
    except Exception as e:
        return {"success": False, "error": f"자막 추출 오류: {e}"}


# ── 3단계: LLM 요약 ───────────────────────────────────────────
SYSTEM_PROMPT = """당신은 유튜브 영상 요약 전문가입니다.
주어진 자막 텍스트를 분석하여 아래 형식으로 한국어 요약을 작성하세요.

## 출력 형식

### 한줄 요약
(영상 핵심 내용을 1문장으로)

### 핵심 키워드
(쉼표로 구분, 5개 이내)

### 주요 내용
(번호 매긴 핵심 포인트 3~7개)

### 상세 요약
(2~3 문단으로 상세 요약)

## 규칙
- 반드시 한국어로 작성
- 자막 특성상 구어체가 포함될 수 있으니, 문어체로 정리
- 불필요한 반복이나 추임새는 제거
- 핵심 정보 위주로 구조화"""


def summarize_text(text: str) -> dict:
    """OpenAI API로 자막 텍스트를 요약한다."""
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        return {"success": False, "error": "OPENAI_API_KEY 환경변수가 설정되지 않았습니다."}

    # 토큰 제한 대비 truncate
    max_chars = 12000
    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars]

    client = openai.OpenAI(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"다음 유튜브 영상 자막을 요약해 주세요:\n\n{text}"},
            ],
            temperature=0.3,
            max_tokens=2000,
        )

        summary = response.choices[0].message.content
        usage = response.usage

        return {
            "success": True,
            "summary": summary,
            "truncated": truncated,
            "model": response.model,
            "token_usage": {
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
            },
        }

    except openai.AuthenticationError:
        return {"success": False, "error": "OpenAI API 키가 유효하지 않습니다."}
    except openai.RateLimitError:
        return {"success": False, "error": "OpenAI API 요청 한도를 초과했습니다."}
    except Exception as e:
        return {"success": False, "error": f"LLM 요약 오류: {e}"}


# ── 메인 실행 ──────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print("사용법: python main.py <YouTube URL 또는 video_id>")
        print('예시:   python main.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"')
        print("        python main.py dQw4w9WgXcQ")
        sys.exit(1)

    raw_input = sys.argv[1].strip()

    # 1단계: URL 파싱
    print(f"[1/3] URL 파싱 중... ({raw_input})")
    video_id = parse_video_id(raw_input)
    if video_id is None:
        print(f"[오류] 유효한 YouTube URL을 인식할 수 없습니다: {raw_input}")
        sys.exit(1)
    print(f"       video_id: {video_id}")

    # 2단계: 자막 추출
    print("[2/3] 자막 추출 중...")
    subtitle_result = extract_subtitle(video_id)
    if not subtitle_result["success"]:
        print(f"[오류] {subtitle_result['error']}")
        sys.exit(1)
    print(f"       자막 길이: {len(subtitle_result['text'])}자 ({subtitle_result['segment_count']}개 세그먼트)")
    print(f"       언어: {subtitle_result['language']} (자동생성: {subtitle_result['is_generated']})")

    # 3단계: LLM 요약
    print("[3/3] LLM 요약 요청 중...")
    summary_result = summarize_text(subtitle_result["text"])
    if not summary_result["success"]:
        print(f"[오류] {summary_result['error']}")
        sys.exit(1)

    # ── 결과 출력 ──────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"  YouTube 영상 요약 - {video_id}")
    print(f"  https://www.youtube.com/watch?v={video_id}")
    print("=" * 60 + "\n")
    print(summary_result["summary"])
    print("\n" + "-" * 60)
    print(f"모델: {summary_result['model']}")
    print(f"토큰: {summary_result['token_usage']['total_tokens']}개 사용")
    if summary_result["truncated"]:
        print("(자막이 길어 일부만 요약되었습니다)")


if __name__ == "__main__":
    main()
