"""Classroom-only conditional branching practice.

Changes are kept in each Streamlit session and never modify the production
plant diagnosis logic, database, or other users' settings.
"""
from __future__ import annotations

import streamlit as st

CONDITIONS = {
    "stem": ("茎が倒れていますか？", "stem_fallen"),
    "dense": ("葉が密集していますか？", "leaves_dense"),
    "support": ("支柱が設置されていますか？", "has_support"),
    "sunlight": ("日当たりは十分ですか？", "enough_sunlight"),
}
DEFAULT_YES = "支柱を立てて誘引しましょう。"
DEFAULT_NO = "葉の重なりを確認しましょう。"


def _setup() -> None:
    defaults = {
        "practice_condition": "stem",
        "practice_yes_advice": DEFAULT_YES,
        "practice_no_advice": DEFAULT_NO,
        "practice_answer": "yes",
        "practice_tab": "easy",
        "practice_tested": False,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _changed() -> None:
    st.session_state.practice_tested = False


def _build_code() -> str:
    _, variable = CONDITIONS[st.session_state.practice_condition]
    yes_text = repr(st.session_state.practice_yes_advice)
    no_text = repr(st.session_state.practice_no_advice)
    return (
        '# AIの判定が「葉が重なっている」ときのアドバイス\n'
        'if ai_result == "葉が重なっている":\n'
        f'    if {variable} == "はい":\n'
        f'        advice = {yes_text}\n'
        '    else:\n'
        f'        advice = {no_text}'
    )


def show() -> None:
    _setup()
    st.markdown("""
    <style>
    .practice-title{font-size:clamp(25px,3vw,32px);font-weight:850;color:#173c2b;margin:4px 0 7px}
    .practice-sub{font-size:14px;color:#627269;margin:0 0 17px}
    .practice-result{background:#f0f8f2;border:1px solid #d7e9db;border-radius:12px;padding:16px 18px}
    .st-key-practice_run button{background:#2f8f47!important;color:#fff!important;border:1px solid #2f8f47!important;border-radius:9px!important}
    .st-key-practice_reset button{background:transparent!important;border:1px solid #d6ded8!important;color:#5b6961!important}
    </style>
    <div class="practice-title">プログラムを改善しよう</div>
    <div class="practice-sub">条件分岐を変えて、植物の状態に合ったアドバイスを考えましょう。</div>
    """, unsafe_allow_html=True)

    with st.container(border=True):
        st.caption("AIの判定結果（練習用）")
        st.markdown("### 葉が重なっている")

    st.markdown("#### ① プログラムを編集する")
    mode = st.segmented_control(
        "編集方法", ["かんたん編集", "Pythonコードを見る"],
        key="practice_mode_selector", default="かんたん編集",
        label_visibility="collapsed",
    )

    if mode != "Pythonコードを見る":
        st.selectbox(
            "追加する条件", options=list(CONDITIONS),
            format_func=lambda key: CONDITIONS[key][0].replace("？", "か"),
            key="practice_condition", on_change=_changed,
        )
        st.markdown(f"**{CONDITIONS[st.session_state.practice_condition][0]}**")
        col_yes, col_no = st.columns(2, gap="medium")
        with col_yes:
            st.markdown("**はい のとき**")
            st.text_area(
                "表示するアドバイス（はい）", key="practice_yes_advice",
                height=104, on_change=_changed, label_visibility="collapsed",
            )
        with col_no:
            st.markdown("**いいえ のとき**")
            st.text_area(
                "表示するアドバイス（いいえ）", key="practice_no_advice",
                height=104, on_change=_changed, label_visibility="collapsed",
            )
    else:
        st.code(_build_code(), language="python")
        st.caption("かんたん編集で設定した条件分岐を、Pythonコードとして表示しています。")

    st.markdown("#### ② プログラムを試す")
    st.radio(
        CONDITIONS[st.session_state.practice_condition][0],
        options=["yes", "no"],
        format_func=lambda value: "はい" if value == "yes" else "いいえ",
        horizontal=True, key="practice_answer", on_change=_changed,
    )
    if st.button("プログラムを実行する", key="practice_run", use_container_width=True):
        st.session_state.practice_tested = True

    if st.session_state.practice_tested:
        text = (st.session_state.practice_yes_advice if st.session_state.practice_answer == "yes"
                else st.session_state.practice_no_advice).strip()
        st.markdown("#### ③ 実行結果")
        with st.container(border=True):
            st.caption("表示されるアドバイス")
            st.markdown(f"### {text or 'アドバイスが設定されていません。'}")

    with st.expander("改善前と比較する"):
        st.markdown("**改善前**：AIが「葉が重なっている」と判定すると、いつも「葉に日光が当たるようにしましょう。」と表示されます。")
        st.markdown("**改善後**：自分で追加した条件への回答に応じて、アドバイスが変わります。")

    st.caption("これは授業用の練習画面です。変更は通常のAI診断や、ほかの利用者には反映されません。")
    if st.button("設定を元に戻す", key="practice_reset"):
        for key in ["practice_condition", "practice_yes_advice", "practice_no_advice", "practice_answer", "practice_tested"]:
            st.session_state.pop(key, None)
        st.rerun()
