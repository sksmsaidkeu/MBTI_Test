# -*- coding: utf-8 -*-
"""
MBTI 채점 로직.

PRD F2 요구사항:
- 문항별 소속 지표(E/I, S/N, T/F, J/P) + 방향(+/-) 메타데이터를 기반으로
  응답값을 가중 합산해 지표별 총점을 산출한다.
- 각 지표 쌍에서 점수가 높은 쪽 알파벳을 채택해 4자리 MBTI 코드를 만든다.
- 동점(총점 0) 시 data.TIE_BREAK_DEFAULT 에 정의된 기본 알파벳을 채택한다.
"""

from data import QUESTIONS, DIMENSION_PAIRS, TIE_BREAK_DEFAULT

DIMENSIONS = ("EI", "SN", "TF", "JP")


def is_complete(answers: dict) -> bool:
    """모든 문항(QUESTIONS)에 대해 응답(1~5)이 존재하는지 확인한다."""
    return all(answers.get(q["id"]) is not None for q in QUESTIONS)


def missing_count(answers: dict) -> int:
    """미응답 문항 개수를 반환한다."""
    return sum(1 for q in QUESTIONS if answers.get(q["id"]) is None)


def calculate_dimension_totals(answers: dict) -> dict:
    """
    지표별 총점을 계산한다.

    각 문항 응답값(1~5)을 3(중립)을 기준으로 -2~+2 범위로 중앙화한 뒤,
    문항의 방향(direction)을 곱해 지표별로 합산한다.
    총점이 양수면 DIMENSION_PAIRS[dim][0] 성향, 음수면 [dim][1] 성향이 우세함을 의미한다.
    """
    totals = {dim: 0 for dim in DIMENSIONS}
    for q in QUESTIONS:
        value = answers.get(q["id"])
        if value is None:
            raise ValueError(f"문항 {q['id']}에 대한 응답이 없습니다.")
        centered = value - 3  # -2 ~ +2
        totals[q["dimension"]] += centered * q["direction"]
    return totals


def totals_to_code(totals: dict) -> str:
    """지표별 총점으로부터 4자리 MBTI 코드를 결정한다 (동점 시 기본값 채택)."""
    letters = []
    for dim in DIMENSIONS:
        total = totals[dim]
        positive_letter, negative_letter = DIMENSION_PAIRS[dim]
        if total > 0:
            letters.append(positive_letter)
        elif total < 0:
            letters.append(negative_letter)
        else:
            letters.append(TIE_BREAK_DEFAULT[dim])
    return "".join(letters)


def calculate_dimension_max(dim: str) -> int:
    """해당 지표에 속한 문항 수 * 2 (문항 1개당 최대 편차) = 이론적 최대 총점."""
    n = sum(1 for q in QUESTIONS if q["dimension"] == dim)
    return n * 2


def dimension_percentages(totals: dict) -> dict:
    """
    지표별 총점을 0~100% 스케일로 변환한다.
    반환값 예: {"EI": {"E": 62.5, "I": 37.5}, ...}
    50%는 정확히 중립(동점)을 의미한다.
    """
    result = {}
    for dim in DIMENSIONS:
        pos_letter, neg_letter = DIMENSION_PAIRS[dim]
        max_total = calculate_dimension_max(dim)
        total = totals[dim]
        pos_pct = 50 + (total / max_total) * 50 if max_total else 50
        pos_pct = max(0.0, min(100.0, pos_pct))
        neg_pct = 100 - pos_pct
        result[dim] = {pos_letter: round(pos_pct, 1), neg_letter: round(neg_pct, 1)}
    return result


def score_survey(answers: dict) -> dict:
    """
    설문 응답을 채점해 결과 dict를 반환한다.

    반환값:
        {
            "code": "INFP",
            "totals": {"EI": -3, "SN": 5, "TF": -2, "JP": 1},
            "percentages": {"EI": {"E": 40.6, "I": 59.4}, ...},
        }
    """
    if not is_complete(answers):
        raise ValueError("모든 문항에 응답해야 채점할 수 있습니다.")
    totals = calculate_dimension_totals(answers)
    code = totals_to_code(totals)
    percentages = dimension_percentages(totals)
    return {"code": code, "totals": totals, "percentages": percentages}
