"""AI生育診断アプリ：プログラム改善（学習用）画面。

本体アプリから:
    import program_improvement
    program_improvement.show()

このファイルだけを起動する場合:
    streamlit run program_improvement.py
"""

import html
import streamlit as st

GREEN = "#3D8162"
EXAMPLES = {
    "葉が重なっている": {"group": "全体", "advice": "葉に日光が当たるようにしましょう。"},
    "誘引必要": {"group": "全体", "advice": "株が倒れ気味なため、誘引をしましょう。"},
    "黄化": {"group": "葉", "advice": "葉の色や水やりの状況を確認しましょう。"},
    "白斑点": {"group": "葉", "advice": "葉の表面や裏側の状態を確認しましょう。"},
    "収穫間近": {"group": "実", "advice": "実の色を確認し、収穫の時期を判断しましょう。"},
}
OPTIONS = {
    "水やりの回数": ["毎日2回以上", "週1回以下"],
    "土の表面": ["乾いている", "湿っている"],
    "日当たり": ["1日3時間以下", "1日8時間程度"],
    "追加条件なし": ["常に"],
}


def _apply_styles():
    st.markdown(
        f"""
<style>
:root{{--green:{GREEN};}}
/* 本体のテーマを大きく変えず、このページ固有の部品のみ調整 */
.pi-brand {{color:{GREEN};font-size:1.1rem;font-weight:800;padding:.3rem 0 .4rem;}}
.pi-step {{display:flex;align-items:center;gap:.65rem;font-size:1.05rem;font-weight:750;color:#283d32;margin:.15rem 0 .5rem;}}
.pi-stepno {{display:inline-grid;place-items:center;background:#e9f3ec;color:{GREEN};border-radius:9px;width:33px;height:33px;flex-shrink:0;}}
.pi-preview {{background:#f4f8f4;border:1px solid #e2ece3;border-radius:12px;padding:14px 17px;color:#31483a;}}
.pi-small-note {{font-size:.86rem;color:#708075;}}
</style>
""",
        unsafe_allow_html=True,
    )


def show():
    """本体 app.py から呼び出す画面。set_page_config は本体側で行う。"""
    _apply_styles()

    st.markdown(
        f'<div class="pi-brand">🌱 AI生育診断アプリ '
        '<span style="color:#93a299;font-size:.73rem;font-weight:500;margin-left:8px;">'
        '学習用</span></div>',
        unsafe_allow_html=True,
    )
    st.divider()
    st.title("プログラムを改善しよう")
    st.caption("診断結果に合った、より具体的なアドバイスを出せるプログラムに改善しましょう。")
    st.write("")

    st.markdown('<div class="pi-step"><span class="pi-stepno">1</span>改善する診断結果を選ぼう</div>', unsafe_allow_html=True)
    st.write("どのような診断結果が出たときのアドバイスを改善しますか？")
    selected = st.selectbox(
        "診断結果", list(EXAMPLES),
        format_func=lambda x: f"{x}（{EXAMPLES[x]['group']}）",
        key="pi_selected",
    )

    st.write("")
    st.divider()
    st.markdown('<div class="pi-step"><span class="pi-stepno">2</span>プログラムを改善しよう</div>', unsafe_allow_html=True)
    st.write("診断結果だけでなく、**観察した様子**も条件にして、アドバイスを出し分けてみましょう。")
    st.markdown(
        '<div class="pi-preview"><span class="pi-small-note">現在のアドバイス</span><br>'
        + html.escape(EXAMPLES[selected]["advice"]) + '</div>',
        unsafe_allow_html=True,
    )
    st.write("")

    condition = st.selectbox("追加する条件", list(OPTIONS), key="pi_condition")
    comparison = st.selectbox("どのようなとき？", OPTIONS[condition], key=f"pi_comparison_{condition}")
    default_if = "水やりや日当たりを確認し、育て方を見直しましょう。"
    default_else = EXAMPLES[selected]["advice"]
    selection_key = f"{selected}|{condition}|{comparison}"
    with st.container(border=True):
        st.markdown("**条件分岐の編集**")
        st.caption("条件に当てはまる場合と、当てはまらない場合で表示するアドバイスを設定します。")
        advice_if = st.text_area(
            "条件に当てはまる場合" if condition != "追加条件なし" else "表示するアドバイス",
            value=default_if,
            height=94,
            key="pi_yes_" + selection_key,
        )
        if condition != "追加条件なし":
            advice_else = st.text_area(
                "条件に当てはまらない場合",
                value=default_else,
                height=94,
                key="pi_no_" + selection_key,
            )
        else:
            advice_else = default_else

    if condition == "追加条件なし":
        source = f"if 診断結果 == {selected!r}:\n    アドバイス = {advice_if!r}"
    else:
        # これは説明用の擬似的な Python コード。判定用の観察変数の接続は別途必要。
        source = (
            f"if 診断結果 == {selected!r}:\n"
            f"    if 観察情報.get({condition!r}) == {comparison!r}:\n"
            f"        アドバイス = {advice_if!r}\n"
            f"    else:\n"
            f"        アドバイス = {advice_else!r}"
        )
    with st.expander("変更したプログラム（Pythonの条件分岐）を見てみる"):
        st.code(source, language="python")
        st.caption("学習用のコード例です。実際のアプリへの反映には、診断結果や観察情報との接続が必要です。")

    st.write("")
    st.divider()
    st.markdown('<div class="pi-step"><span class="pi-stepno">3</span>実行結果を確認しよう</div>', unsafe_allow_html=True)
    st.write("観察情報を変えて、アドバイスがどう切り替わるか確かめましょう。")
    observed = st.radio(
        "試す条件", ["条件に当てはまる", "条件に当てはまらない"],
        horizontal=True,
        disabled=(condition == "追加条件なし"),
        key="pi_observed",
    )
    if st.button("▶ プログラムを実行する", type="primary", use_container_width=True, key="pi_run"):
        st.session_state["pi_preview"] = (
            selected, condition, comparison, advice_if, advice_else, observed,
        )
    if "pi_preview" in st.session_state:
        sel, cond, comp, yes, no, obs = st.session_state["pi_preview"]
        st.success("実行結果")
        with st.container(border=True):
            st.markdown("**🌿 AI診断結果（表示例）**")
            suffix = (
                f" ／ {cond}：{comp if obs == '条件に当てはまる' else '条件に当てはまらない状態'}"
                if cond != "追加条件なし" else ""
            )
            st.caption(f"診断：{sel}" + suffix)
            st.markdown("**栽培アドバイス**")
            st.write(yes if (obs == "条件に当てはまる" or cond == "追加条件なし") else no)
        st.caption("※ 学習用の模擬実行です。写真をAIで再診断したり、本番のアプリを書き換えたりはしません。")

    st.write("")
    st.markdown(
        '<div class="pi-small-note" style="text-align:center;margin-top:1.3rem;">'
        '‹ ホームに戻る（本体アプリ側の画面遷移に接続）</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="プログラムを改善しよう | AI生育診断アプリ", page_icon="🌱", layout="centered")
    show()
