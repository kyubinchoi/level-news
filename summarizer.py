import json
import os

from anthropic import Anthropic

MODEL = "claude-sonnet-5"

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY가 설정되어 있지 않습니다. .env 파일이나 환경변수에 키를 넣어주세요."
            )
        _client = Anthropic(api_key=api_key)
    return _client


TRANSLATION_DESC = (
    "content_en을 해설이나 요약이 아니라, 자연스러운 한국어로 그대로 옮긴 정확한 번역. "
    "content_en과 같은 개수의 문장으로 대응되게 번역한다."
)


def _level_schema(level_desc: str, sentence_count: str) -> dict:
    return {
        "type": "object",
        "properties": {
            "headline_kr": {
                "type": "string",
                "description": "이 단계 눈높이에 맞는 짧고 흥미로운 한국어 헤드라인",
            },
            "content_en": {
                "type": "string",
                "description": f"{level_desc} {sentence_count}",
            },
            "translation_kr": {
                "type": "string",
                "description": TRANSLATION_DESC,
            },
            "vocab": {
                "type": "array",
                "description": "이 단계 content_en에 나온 핵심 단어/표현 3~5개",
                "items": {
                    "type": "object",
                    "properties": {
                        "word": {"type": "string"},
                        "meaning_kr": {"type": "string"},
                        "example": {"type": "string"},
                    },
                    "required": ["word", "meaning_kr"],
                },
                "maxItems": 5,
            },
        },
        "required": ["headline_kr", "content_en", "translation_kr", "vocab"],
    }


TOOL_SCHEMA = {
    "name": "record_leveled_article",
    "description": (
        "영어 학습자를 위해 하나의 뉴스 기사를 영어 실력 1~3단계로 각각 다시 쓰고, "
        "주제와 관련된 배경 상식도 함께 기록한다."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "trivia_kr": {
                "type": "string",
                "description": (
                    "이 기사 주제와 관련된 흥미로운 배경지식/상식을 한국어 2~3문장으로. "
                    "'뉴스 상식' 배너에 그대로 노출되므로 기사 자체의 요약이 아니라 "
                    "관련 배경 지식(역사, 통계, 용어 설명 등)을 다룬다."
                ),
            },
            "level1": _level_schema(
                "CEFR A1~A2 수준의 아주 쉬운 영어로 다시 쓴다. 짧고 단순한 문장, "
                "가장 기본적인 단어만 사용하고 관용구는 피한다. 문장 수를 늘리더라도 "
                "각 문장은 짧고 쉽게 유지한다.",
                "6~8문장.",
            ),
            "level2": _level_schema(
                "CEFR B1~B2 수준의 중간 난이도 영어로 다시 쓴다. 일반적인 뉴스 어휘와 "
                "약간 복잡한 문장 구조를 사용해도 되지만, 여전히 명확하고 읽기 쉬워야 한다.",
                "5~7문장.",
            ),
            "level3": _level_schema(
                "CEFR C1 이상, 실제 신문 기사와 거의 비슷한 수준의 영어로 다시 쓴다. "
                "자연스러운 저널리즘 문체, 관용구, 수동태, 복잡한 절을 자유롭게 사용해도 되고 "
                "지나치게 단순화하지 않는다.",
                "7~10문장.",
            ),
        },
        "required": ["trivia_kr", "level1", "level2", "level3"],
    },
}

_LEAK_MARKERS = ("</", "<parameter", "<invoke")


def _strip_leaks(value):
    if isinstance(value, str):
        cut_index = min(
            (idx for idx in (value.find(marker) for marker in _LEAK_MARKERS) if idx != -1),
            default=None,
        )
        return value[:cut_index].strip() if cut_index is not None else value
    if isinstance(value, dict):
        return {k: _strip_leaks(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_strip_leaks(v) for v in value]
    return value


def _is_valid(result: dict) -> bool:
    if not result.get("trivia_kr"):
        return False
    for level_key in ("level1", "level2", "level3"):
        level = result.get(level_key)
        if not isinstance(level, dict):
            return False
        if not level.get("headline_kr") or not level.get("content_en") or not level.get("translation_kr"):
            return False
        if not isinstance(level.get("vocab"), list) or len(level["vocab"]) == 0:
            return False
    return True


def summarize_article_leveled(source: str, title: str, original_summary: str) -> dict:
    """기사 정보를 받아 {trivia_kr, level1, level2, level3} 딕셔너리를 반환."""
    client = _get_client()

    user_text = (
        f"Source: {source}\n"
        f"Title: {title}\n"
        f"Original summary/snippet: {original_summary}\n\n"
        "위 뉴스 기사 정보를 바탕으로 record_leveled_article 도구를 호출해서 "
        "1단계(초급), 2단계(중급), 3단계(고급) 버전과 뉴스 상식을 모두 만들어줘."
    )

    for attempt in range(2):
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            tools=[TOOL_SCHEMA],
            tool_choice={"type": "tool", "name": "record_leveled_article"},
            messages=[{"role": "user", "content": user_text}],
        )

        result = None
        for block in response.content:
            if block.type == "tool_use":
                result = block.input
                break

        if result is not None:
            result = _strip_leaks(result)
            if _is_valid(result):
                return result

        print(
            f"[summarizer] 시도 {attempt + 1} 실패 — stop_reason={response.stop_reason}, "
            f"title={title[:50]!r}"
        )

        if attempt == 0:
            continue

    raise RuntimeError("Claude 응답이 비어있거나 형식이 깨져서 재시도 후에도 실패했습니다.")


def vocab_to_json(vocab: list) -> str:
    return json.dumps(vocab, ensure_ascii=False)
