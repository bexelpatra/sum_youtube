"""
n8n Code Node - 결과 포맷터
============================
OpenAI API 응답을 파싱하여 최종 출력 형태로 정리합니다.
"""

import json
from datetime import datetime

items = _input.all()
prev = items[0].json

# ── OpenAI 응답 파싱 ───────────────────────────────────────────
# HTTP Request 노드가 반환한 OpenAI API 응답 구조에서 요약 텍스트 추출
# n8n HTTP Request 노드는 응답 body를 그대로 json에 넣어줍니다.

try:
    # HTTP Request 노드 출력 형태
    choices = prev.get("choices", [])
    if choices:
        summary_text = choices[0].get("message", {}).get("content", "")
    else:
        # OpenAI 내장 노드 사용 시 출력 형태가 다를 수 있음
        summary_text = prev.get("text", prev.get("content", ""))

    if not summary_text:
        return [
            {
                "json": {
                    "success": False,
                    "error": "LLM 응답에서 요약 텍스트를 추출할 수 없습니다.",
                    "raw_response": json.dumps(prev, ensure_ascii=False)[:500],
                }
            }
        ]

    # ── 토큰 사용량 (있으면 포함) ──────────────────────────────
    usage = prev.get("usage", {})

    # ── 최종 출력 구성 ─────────────────────────────────────────
    video_id = prev.get("video_id", items[0].json.get("video_id", "unknown"))

    result = {
        "success": True,
        "video_id": video_id,
        "video_url": f"https://www.youtube.com/watch?v={video_id}",
        "summary": summary_text,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "model": prev.get("model", "gpt-4o"),
    }

    if usage:
        result["token_usage"] = {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }

    return [{"json": result}]

except Exception as e:
    return [
        {
            "json": {
                "success": False,
                "error": f"결과 포맷팅 중 오류 발생: {str(e)}",
            }
        }
    ]
