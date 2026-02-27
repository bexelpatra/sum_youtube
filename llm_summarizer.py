"""
n8n Code Node - LLM 자막 요약기
================================
추출된 자막 텍스트를 OpenAI API를 통해 요약합니다.

사전 조건:
  - n8n Credential에 OpenAI API Key가 등록되어 있어야 합니다.
  - 이 스크립트는 n8n의 HTTP Request 노드와 함께 사용하거나,
    단독 Code Node에서 직접 API를 호출합니다.

참고: n8n Code Node(Python)에서는 외부 HTTP 호출이 제한될 수 있습니다.
      그 경우 이 노드 대신 n8n의 "HTTP Request" 노드나
      "OpenAI" 내장 노드를 사용하세요. 아래는 두 가지 방식 모두 대응합니다.
"""

import json

items = _input.all()
prev = items[0].json

# ── 이전 노드 실패 시 조기 종료 ────────────────────────────────
if not prev.get("success", False):
    return [{"json": prev}]

subtitle_text = prev.get("text", "")
video_id = prev.get("video_id", "")

if not subtitle_text:
    return [
        {
            "json": {
                "success": False,
                "video_id": video_id,
                "error": "요약할 자막 텍스트가 비어 있습니다.",
            }
        }
    ]

# ── 토큰 제한 대비: 자막이 너무 길면 앞부분만 사용 ─────────────
MAX_CHARS = 12000  # GPT-4o 기준 약 4000토큰
truncated = False
if len(subtitle_text) > MAX_CHARS:
    subtitle_text = subtitle_text[:MAX_CHARS]
    truncated = True

# ── LLM 요약 프롬프트 구성 ─────────────────────────────────────
system_prompt = """당신은 유튜브 영상 요약 전문가입니다.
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

user_prompt = f"다음 유튜브 영상 자막을 요약해 주세요:\n\n{subtitle_text}"

# ── HTTP Request 노드용 출력 (OpenAI API 페이로드) ──────────────
# n8n에서 이 노드 뒤에 HTTP Request 노드를 배치하여 OpenAI API를 호출합니다.
openai_payload = {
    "model": "gpt-4o",
    "messages": [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    "temperature": 0.3,
    "max_tokens": 2000,
}

return [
    {
        "json": {
            "success": True,
            "video_id": video_id,
            "truncated": truncated,
            "original_length": len(prev.get("text", "")),
            "openai_payload": openai_payload,
        }
    }
]
