# YouTube 자동 요약 봇 (n8n)

Webhook으로 YouTube URL을 받아 자막을 추출하고, LLM으로 요약하여 반환하는 n8n 워크플로우입니다.

---

## 아키텍처

```
POST /youtube-summary
  { "youtube_url": "https://www.youtube.com/watch?v=..." }
         │
         ▼
┌─────────────────┐
│ Webhook Trigger  │  HTTP POST 요청 수신
└────────┬────────┘
         ▼
┌─────────────────┐
│   URL Parser     │  YouTube URL → video_id 추출
└────────┬────────┘
         ▼
┌─────────────────┐
│Subtitle Extractor│  video_id → 한국어 자막 텍스트
└────────┬────────┘
         ▼
┌─────────────────┐
│ LLM Summarizer   │  자막 텍스트 → OpenAI API 페이로드 생성
└────────┬────────┘
         ▼
┌─────────────────┐
│ OpenAI API Call  │  HTTP Request로 GPT-4o 요약 요청
└────────┬────────┘
         ▼
┌─────────────────┐
│Result Formatter  │  API 응답 → 구조화된 요약 결과
└────────┬────────┘
         ▼
┌─────────────────┐
│Webhook Response  │  최종 JSON 응답 반환
└─────────────────┘
```

---

## 프로젝트 파일 구조

```
sum_youtube/
├── url_parser.py                # 노드 1: YouTube URL 파서
├── youtube_subtitle_extractor.py # 노드 2: 자막 추출기
├── llm_summarizer.py            # 노드 3: LLM 요약 프롬프트 생성
├── result_formatter.py          # 노드 4: 결과 포맷터
├── n8n_workflow.json            # n8n import용 전체 워크플로우
└── PROJECT_GUIDE.md             # 이 문서
```

---

## 설치 및 설정

### 1. 사전 요구사항

| 항목 | 요구사항 |
|------|----------|
| n8n | v1.0 이상 (Python Code Node 지원) |
| Python | 3.9 이상 (n8n 서버에 설치) |
| OpenAI API Key | GPT-4o 사용 가능한 키 |

### 2. Python 패키지 설치

n8n이 실행되는 서버에서:

```bash
pip install youtube-transcript-api
```

> **Docker 사용 시:**
> n8n Docker 이미지에 Python과 pip가 포함되어 있어야 합니다.
> 커스텀 Dockerfile로 패키지를 추가 설치하세요:
> ```dockerfile
> FROM n8nio/n8n:latest
> USER root
> RUN apk add --no-cache python3 py3-pip
> RUN pip3 install youtube-transcript-api
> USER node
> ```

### 3. n8n 워크플로우 가져오기

1. n8n 대시보드 → **Workflows** → **Import from File**
2. `n8n_workflow.json` 선택
3. **OpenAI API Call** 노드 클릭 → Credential에 본인의 OpenAI API Key 연결
4. **Webhook Trigger** 노드에서 Webhook URL 확인

### 4. OpenAI Credential 설정

1. n8n → **Settings** → **Credentials** → **New Credential**
2. **OpenAI API** 선택
3. API Key 입력 후 저장
4. **OpenAI API Call** 노드의 credential을 방금 만든 것으로 변경

---

## 사용법

### API 호출

```bash
curl -X POST http://your-n8n-host/webhook/youtube-summary \
  -H "Content-Type: application/json" \
  -d '{"youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'
```

### 지원하는 URL 형식

| 형식 | 예시 |
|------|------|
| 일반 | `https://www.youtube.com/watch?v=VIDEO_ID` |
| 단축 | `https://youtu.be/VIDEO_ID` |
| Shorts | `https://www.youtube.com/shorts/VIDEO_ID` |
| Embed | `https://www.youtube.com/embed/VIDEO_ID` |
| Live | `https://www.youtube.com/live/VIDEO_ID` |
| ID 직접 | `dQw4w9WgXcQ` (11자리 문자열) |

### 응답 예시 (성공)

```json
{
  "success": true,
  "video_id": "dQw4w9WgXcQ",
  "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "summary": "### 한줄 요약\n...\n\n### 핵심 키워드\n...\n\n### 주요 내용\n...\n\n### 상세 요약\n...",
  "created_at": "2026-02-27T12:00:00Z",
  "model": "gpt-4o",
  "token_usage": {
    "prompt_tokens": 1500,
    "completion_tokens": 800,
    "total_tokens": 2300
  }
}
```

### 응답 예시 (실패)

```json
{
  "success": false,
  "video_id": "invalid_id",
  "error": "자막 기능이 비활성화된 영상입니다."
}
```

---

## 각 노드 상세 설명

### 노드 1: URL Parser (`url_parser.py`)

- **역할**: 다양한 YouTube URL 형식에서 11자리 `video_id`를 추출
- **정규식 기반**: 6가지 URL 패턴 + 순수 ID 입력 지원
- **실패 시**: `success: false`와 에러 메시지 반환 → 이후 노드들이 조기 종료

### 노드 2: Subtitle Extractor (`youtube_subtitle_extractor.py`)

- **역할**: `youtube-transcript-api`로 자막 추출
- **자막 탐색 우선순위**:
  1. 한국어 수동 자막 (크리에이터 업로드)
  2. 한국어 자동생성 자막 (YouTube AI)
  3. 영어 자막 → 한국어 번역 (폴백)
- **예외 처리**: 자막 비활성화, 영상 없음, 자막 없음, 기타 오류

### 노드 3: LLM Summarizer (`llm_summarizer.py`)

- **역할**: 자막 텍스트를 OpenAI API 요청 페이로드로 변환
- **토큰 제한 대비**: 자막 12,000자 초과 시 자동 truncate
- **프롬프트 구조**: 한줄 요약 / 키워드 / 주요 내용 / 상세 요약
- **출력**: `openai_payload` 객체 (다음 HTTP Request 노드가 사용)

### 노드 4: OpenAI API Call (n8n HTTP Request)

- **역할**: LLM Summarizer가 만든 페이로드로 OpenAI API 호출
- **설정 필요**: n8n Credential에 OpenAI API Key 등록

### 노드 5: Result Formatter (`result_formatter.py`)

- **역할**: OpenAI 응답에서 요약 텍스트를 추출하고 최종 구조화
- **포함 정보**: 요약문, 영상 URL, 생성 시각, 토큰 사용량

---

## 자막 탐색 흐름도

```
video_id 입력
    │
    ▼
한국어 수동 자막 있음? ──Yes──▶ 사용
    │No
    ▼
한국어 자동생성 자막 있음? ──Yes──▶ 사용
    │No
    ▼
영어 자막 있음? ──Yes──▶ 한국어로 번역하여 사용
    │No
    ▼
에러 반환: "자막을 찾을 수 없습니다"
```

---

## 에러 처리 요약

| 단계 | 에러 상황 | 처리 방식 |
|------|----------|----------|
| URL Parser | URL 형식 불일치 | `success: false` + 에러 메시지 |
| Subtitle | 자막 비활성화 | `TranscriptsDisabled` catch |
| Subtitle | 영상 없음 | `VideoUnavailable` catch |
| Subtitle | 자막 없음 | 3단계 폴백 후 에러 |
| Summarizer | 빈 텍스트 | 조기 종료 |
| Summarizer | 텍스트 너무 김 | 12,000자로 자동 truncate |
| Formatter | API 응답 파싱 실패 | raw 응답 일부 포함하여 에러 |
| 공통 | 이전 노드 실패 | `success` 플래그 체크 → 패스스루 |

---

## 커스터마이징 가이드

### 요약 프롬프트 변경

`llm_summarizer.py`의 `system_prompt` 변수를 수정하세요. 예시:

```python
# 간단 요약만 원할 때
system_prompt = "자막을 3줄로 요약해 주세요. 한국어로 작성하세요."

# 영어 요약이 필요할 때
system_prompt = "Summarize the transcript in English, 5 bullet points."
```

### LLM 모델 변경

`llm_summarizer.py`의 `openai_payload`에서 모델명을 변경:

```python
"model": "gpt-4o-mini",   # 더 저렴하고 빠른 모델
"model": "gpt-4o",        # 기본값, 가장 정확
```

### 자막 최대 길이 조정

`llm_summarizer.py`의 `MAX_CHARS` 값을 조정:

```python
MAX_CHARS = 24000  # 긴 영상 대응 (토큰 비용 증가)
MAX_CHARS = 6000   # 비용 절약
```

---

## 확장 아이디어

- **Slack/Discord 연동**: Webhook Response 대신 Slack 노드로 요약 전송
- **Google Sheets 저장**: 요약 결과를 스프레드시트에 자동 기록
- **스케줄링**: 특정 채널의 새 영상을 주기적으로 요약
- **다국어 지원**: URL Parser에 `target_language` 파라미터 추가
- **음성 기반 요약**: 자막 없는 영상은 Whisper API로 음성→텍스트 변환
