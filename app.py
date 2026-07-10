# -*- coding: utf-8 -*-
"""
MBTI 자가진단 웹앱 (Streamlit).

구성:
- 사이드바 메뉴: "성격유형 진단" / "16유형 도감"
- 성격유형 진단: 30문항 설문 -> 채점 -> 결과 화면 (동일 화면 내에서 상태 전환)
- 16유형 도감: 16개 유형을 탭으로 나열, 결과 화면과 동일한 데이터(MBTI_TYPES) 재사용

참고: 본 앱은 참고용 재미 콘텐츠이며 공식 심리검사를 대체하지 않는다.
"""

import streamlit as st

from data import QUESTIONS, MBTI_TYPES, LIKERT_LABELS, DIMENSION_PAIRS
from scoring import is_complete, missing_count, score_survey

DISCLAIMER = "본 결과는 참고용이며 공식 심리검사를 대체하지 않습니다."

# 설문 문항을 지표별로 묶어 보여주기 위한 섹션 메타데이터 (아이콘 + 안내 라벨)
DIMENSION_META = {
    "EI": ("🔋", "에너지 방향 — 외향(E) · 내향(I)"),
    "SN": ("🔍", "정보 인식 방식 — 감각(S) · 직관(N)"),
    "TF": ("⚖️", "판단 기준 — 사고(T) · 감정(F)"),
    "JP": ("🗓️", "생활 양식 — 판단(J) · 인식(P)"),
}

st.set_page_config(page_title="MBTI 자가진단", page_icon="🧭", layout="centered")

# 지표별 성향 비율을 좌우 대비 막대로 보여주기 위한 최소한의 커스텀 스타일
st.markdown(
    """
    <style>
    .mbti-bar-row { margin-bottom: 14px; }
    .mbti-bar-labels {
        display: flex;
        justify-content: space-between;
        font-size: 0.85rem;
        color: #6b7280;
        margin-bottom: 4px;
    }
    .mbti-bar-labels .mbti-bar-winner { font-weight: 700; color: #1f2937; }
    .mbti-bar-track {
        display: flex;
        height: 10px;
        width: 100%;
        border-radius: 999px;
        overflow: hidden;
        background: #e5e7eb;
    }
    .mbti-bar-fill-pos { background: #6366f1; height: 100%; }
    .mbti-bar-fill-neg { background: #d1d5db; height: 100%; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── 세션 상태 초기화 ──────────────────────────────────────────────
def init_session_state():
    if "answers" not in st.session_state:
        st.session_state.answers = {q["id"]: None for q in QUESTIONS}
    if "result" not in st.session_state:
        st.session_state.result = None  # score_survey()의 반환값(dict) 저장


def reset_survey():
    st.session_state.answers = {q["id"]: None for q in QUESTIONS}
    st.session_state.result = None
    # 라디오 위젯은 key에 값이 남아있으면 index 인자를 무시하고 이전 선택을 그대로
    # 유지하므로, 문항별 위젯 상태도 함께 지워야 화면이 실제로 초기화된다.
    for q in QUESTIONS:
        st.session_state.pop(f"q_{q['id']}", None)


init_session_state()


# ── 공통 렌더링 함수 (결과 화면 / 16유형 도감이 공유) ───────────────
def render_dimension_bar(dim: str, pct: dict):
    """지표 하나(EI/SN/TF/JP)를 좌(긍정 알파벳)-우(부정 알파벳) 대비 막대로 표시한다."""
    pos_letter, neg_letter = DIMENSION_PAIRS[dim]
    pos_pct, neg_pct = pct[pos_letter], pct[neg_letter]
    winner = pos_letter if pos_pct >= neg_pct else neg_letter

    def label(letter, value, is_left):
        cls = "mbti-bar-winner" if letter == winner else ""
        text = f"{letter} {value:.0f}%" if is_left else f"{value:.0f}% {letter}"
        return f'<span class="{cls}">{text}</span>'

    st.markdown(
        f"""
        <div class="mbti-bar-row">
            <div class="mbti-bar-labels">
                {label(pos_letter, pos_pct, True)}
                {label(neg_letter, neg_pct, False)}
            </div>
            <div class="mbti-bar-track">
                <div class="mbti-bar-fill-pos" style="width:{pos_pct}%;"></div>
                <div class="mbti-bar-fill-neg" style="width:{neg_pct}%;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_type_card(code: str, dim_percentages: dict | None = None):
    """MBTI_TYPES[code] 데이터를 기반으로 유형 정보를 렌더링한다."""
    info = MBTI_TYPES[code]
    with st.container(border=True):
        st.markdown(f"### {code} · {info['nickname']}")
        st.write(info["description"])

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**강점**")
            for s in info["strengths"]:
                st.markdown(f"- {s}")
        with col2:
            st.markdown("**약점(주의점)**")
            for w in info["weaknesses"]:
                st.markdown(f"- {w}")

        if dim_percentages:
            st.markdown("**지표별 성향 비율**")
            for dim in DIMENSION_PAIRS:
                render_dimension_bar(dim, dim_percentages[dim])


# ── 페이지: 성격유형 진단 ────────────────────────────────────────
def render_diagnosis_page():
    st.title("🧭 MBTI 성격유형 진단")
    st.caption(DISCLAIMER)

    if st.session_state.result is None:
        render_survey_form()
    else:
        render_result()


def render_survey_form():
    st.write("아래 30개 문항에 모두 응답한 뒤 '결과 보기' 버튼을 눌러주세요.")

    # 실제 진행률은 문항을 모두 그린 뒤에 정확히 계산되므로, 자리만 먼저 잡아두고
    # 나중에 progress_placeholder.progress(...)로 값을 채워 넣는다.
    progress_placeholder = st.empty()
    st.divider()

    current_dim = None
    for q in QUESTIONS:
        if q["dimension"] != current_dim:
            current_dim = q["dimension"]
            if q["id"] != 1:
                st.divider()
            icon, label = DIMENSION_META[current_dim]
            st.markdown(f"#### {icon} {label}")

        current = st.session_state.answers.get(q["id"])
        current_index = current - 1 if current is not None else None
        choice = st.radio(
            label=f"{q['id']}. {q['text']}",
            options=[1, 2, 3, 4, 5],
            index=current_index,
            format_func=lambda v: LIKERT_LABELS[v - 1],
            key=f"q_{q['id']}",
            horizontal=True,
        )
        st.session_state.answers[q["id"]] = choice

    st.divider()

    remaining = missing_count(st.session_state.answers)
    answered = len(QUESTIONS) - remaining
    all_done = remaining == 0

    progress_placeholder.progress(
        answered / len(QUESTIONS),
        text=f"{answered} / {len(QUESTIONS)}문항 응답 완료",
    )

    if not all_done:
        st.warning(f"아직 응답하지 않은 문항이 {remaining}개 있습니다. 모든 문항에 응답해주세요.")

    if st.button("결과 보기", type="primary", disabled=not all_done):
        st.session_state.result = score_survey(st.session_state.answers)
        st.rerun()


def render_result():
    result = st.session_state.result
    code = result["code"]

    st.success(f"당신의 MBTI 유형은 **{code}** 입니다!")
    render_type_card(code, dim_percentages=result["percentages"])

    st.divider()
    st.caption(DISCLAIMER)

    if st.button("다시 검사하기"):
        reset_survey()
        st.rerun()


# ── 페이지: 16유형 도감 ──────────────────────────────────────────
def render_dictionary_page():
    st.title("📚 16유형 도감")
    st.caption("성격유형 진단 결과 화면과 동일한 데이터를 사용합니다.")

    codes = list(MBTI_TYPES.keys())
    tabs = st.tabs(codes)
    for tab, code in zip(tabs, codes):
        with tab:
            render_type_card(code)


# ── 메인 네비게이션 ───────────────────────────────────────────────
st.sidebar.title("메뉴")
page = st.sidebar.radio("이동", ["성격유형 진단", "16유형 도감"], label_visibility="collapsed")

if page == "성격유형 진단":
    render_diagnosis_page()
else:
    render_dictionary_page()
