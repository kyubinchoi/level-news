"""
5문항짜리 영어 수준 진단 퀴즈 (어휘/문법/독해 객관식).
쉬움 -> 어려움 순으로 배치되어 있고, 맞은 개수로 1~3단계를 산출한다.
각 문항 마지막 보기는 "모르겠음"으로 고정 (정답이 될 수 없음).
"""

IDK_CHOICE = "모르겠어요"

QUESTIONS = [
    {
        "id": 1,
        "skill": "grammar",
        "passage": None,
        "question": 'She _____ to the store every morning.',
        "choices": ["go", "goes", "going", IDK_CHOICE],
        "answer_index": 1,
    },
    {
        "id": 2,
        "skill": "reading",
        "passage": (
            "The weather was cold and rainy, so John decided to stay home and read a book."
        ),
        "question": "Why did John stay home?",
        "choices": [
            "He was sick",
            "The weather was bad",
            "He finished his homework",
            IDK_CHOICE,
        ],
        "answer_index": 1,
    },
    {
        "id": 3,
        "skill": "vocab",
        "passage": None,
        "question": (
            "Despite the company's financial difficulties, the CEO remained _____ about the "
            "future, insisting that recovery was within reach."
        ),
        "choices": ["pessimistic", "optimistic", "indifferent", IDK_CHOICE],
        "answer_index": 1,
    },
    {
        "id": 4,
        "skill": "reading",
        "passage": (
            "Analysts warn that the central bank's decision to raise interest rates could "
            "dampen consumer spending, even as inflation shows signs of easing."
        ),
        "question": 'What does "dampen" most likely mean in this context?',
        "choices": ["Increase", "Reduce", "Explain", IDK_CHOICE],
        "answer_index": 1,
    },
    {
        "id": 5,
        "skill": "reading",
        "passage": (
            "While proponents argue that the policy will bolster economic resilience in the "
            "long run, critics contend that its short-term costs—job losses and reduced "
            "investment—outweigh any prospective benefits, a tension that has stalled "
            "legislative progress for months."
        ),
        "question": "What is the main tension described in this passage?",
        "choices": [
            "정책이 즉시 효과를 낼지 여부",
            "정책의 장기적 이점과 단기적 비용 사이의 대립",
            "실업률과 물가상승률의 관계",
            IDK_CHOICE,
        ],
        "answer_index": 1,
    },
]


def score_quiz(answers: dict) -> int:
    """answers: {question_id(str or int): chosen_index}. 맞은 개수를 반환."""
    correct = 0
    for q in QUESTIONS:
        chosen = answers.get(str(q["id"]))
        if chosen is None:
            chosen = answers.get(q["id"])
        if chosen is not None and int(chosen) == q["answer_index"]:
            correct += 1
    return correct


def level_from_score(correct_count: int) -> int:
    if correct_count <= 1:
        return 1
    if correct_count <= 3:
        return 2
    return 3
