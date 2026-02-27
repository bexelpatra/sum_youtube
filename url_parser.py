"""
n8n Code Node - YouTube URL 파서
================================
다양한 형식의 YouTube URL에서 video_id를 추출합니다.

지원 URL 형식:
  - https://www.youtube.com/watch?v=VIDEO_ID
  - https://youtu.be/VIDEO_ID
  - https://www.youtube.com/shorts/VIDEO_ID
  - https://www.youtube.com/embed/VIDEO_ID
  - https://www.youtube.com/live/VIDEO_ID
  - 순수 video_id 문자열 (11자)
"""

import re

items = _input.all()
raw_input = items[0].json.get("youtube_url", "").strip()

if not raw_input:
    return [{"json": {"success": False, "error": "youtube_url이 제공되지 않았습니다."}}]

# ── video_id 추출 패턴 ─────────────────────────────────────────
PATTERNS = [
    # youtube.com/watch?v=ID
    r"(?:youtube\.com/watch\?.*v=)([a-zA-Z0-9_-]{11})",
    # youtu.be/ID
    r"(?:youtu\.be/)([a-zA-Z0-9_-]{11})",
    # youtube.com/shorts/ID
    r"(?:youtube\.com/shorts/)([a-zA-Z0-9_-]{11})",
    # youtube.com/embed/ID
    r"(?:youtube\.com/embed/)([a-zA-Z0-9_-]{11})",
    # youtube.com/live/ID
    r"(?:youtube\.com/live/)([a-zA-Z0-9_-]{11})",
]

video_id = None

for pattern in PATTERNS:
    match = re.search(pattern, raw_input)
    if match:
        video_id = match.group(1)
        break

# 패턴 매칭 실패 시, 입력값 자체가 11자 video_id인지 확인
if video_id is None:
    if re.fullmatch(r"[a-zA-Z0-9_-]{11}", raw_input):
        video_id = raw_input

if video_id is None:
    return [
        {
            "json": {
                "success": False,
                "error": f"유효한 YouTube URL 또는 video_id를 인식할 수 없습니다: {raw_input}",
            }
        }
    ]

return [
    {
        "json": {
            "success": True,
            "video_id": video_id,
            "source_url": raw_input,
        }
    }
]
