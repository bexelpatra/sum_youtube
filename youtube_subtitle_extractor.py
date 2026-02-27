"""
n8n Code Node - YouTube 한국어 자막 추출기
==========================================
n8n 워크플로우에서 Code Node(Python)에 붙여넣어 사용합니다.

입력: 이전 노드에서 전달된 video_id (예: "dQw4w9WgXcQ")
출력: 추출된 자막 텍스트 또는 에러 메시지
"""

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
    NoTranscriptAvailable,
)

# ── n8n 입력 처리 ──────────────────────────────────────────────
# n8n Code Node에서는 이전 노드의 출력을 _input.all() 로 받습니다.
items = _input.all()
video_id = items[0].json.get("video_id", "")

if not video_id:
    return [{"json": {"success": False, "error": "video_id가 제공되지 않았습니다."}}]

# ── 자막 추출 ──────────────────────────────────────────────────
try:
    # 1순위: 한국어 수동 자막 → 2순위: 한국어 자동생성 자막
    transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

    transcript = None

    # 수동 자막에서 한국어 찾기
    try:
        transcript = transcript_list.find_transcript(["ko"])
    except NoTranscriptFound:
        pass

    # 수동 자막이 없으면 자동생성 자막에서 찾기
    if transcript is None:
        try:
            generated = transcript_list.find_generated_transcript(["ko"])
            transcript = generated
        except NoTranscriptFound:
            pass

    # 한국어 자막이 아예 없으면 영어 자막 → 한국어 번역 시도
    if transcript is None:
        try:
            en_transcript = transcript_list.find_transcript(["en"])
            transcript = en_transcript.translate("ko")
        except (NoTranscriptFound, Exception):
            pass

    if transcript is None:
        return [
            {
                "json": {
                    "success": False,
                    "video_id": video_id,
                    "error": "한국어 자막을 찾을 수 없고, 영어→한국어 번역도 불가능합니다.",
                    "hint": "해당 영상에 자막이 존재하는지 확인해 주세요.",
                }
            }
        ]

    # 자막 데이터 가져오기
    fetched = transcript.fetch()

    # 텍스트만 이어붙이기 (타임스탬프 제거)
    full_text = " ".join(entry["text"] for entry in fetched)

    return [
        {
            "json": {
                "success": True,
                "video_id": video_id,
                "language": transcript.language_code,
                "is_generated": transcript.is_generated,
                "is_translated": transcript.is_translatable,
                "text": full_text,
                "segment_count": len(fetched),
            }
        }
    ]

# ── 예외 처리 ──────────────────────────────────────────────────
except TranscriptsDisabled:
    return [
        {
            "json": {
                "success": False,
                "video_id": video_id,
                "error": "이 영상은 자막 기능이 비활성화되어 있습니다.",
            }
        }
    ]

except VideoUnavailable:
    return [
        {
            "json": {
                "success": False,
                "video_id": video_id,
                "error": "영상을 찾을 수 없습니다. video_id를 확인해 주세요.",
            }
        }
    ]

except NoTranscriptAvailable:
    return [
        {
            "json": {
                "success": False,
                "video_id": video_id,
                "error": "이 영상에는 사용 가능한 자막이 없습니다.",
            }
        }
    ]

except Exception as e:
    return [
        {
            "json": {
                "success": False,
                "video_id": video_id,
                "error": f"예상치 못한 오류가 발생했습니다: {str(e)}",
            }
        }
    ]
