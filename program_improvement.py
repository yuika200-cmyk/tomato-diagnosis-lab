"""AI生育診断アプリ：プログラム改善（学習用）画面。

本体アプリから:
    import program_improvement
    program_improvement.show()

このファイルだけを起動する場合:
    streamlit run program_improvement.py
"""

import html
import streamlit as st

GREEN = "#0C6844"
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
    # CSS は f-string にしない。CSS の波かっこを Python が解釈しないようにする。
    css = """
<style>
:root {--green:__GREEN__;}
.pi-brand {color:__GREEN__;font-size:1.1rem;font-weight:800;padding:.3rem 0 .4rem;}
.pi-step {display:flex;align-items:center;gap:.65rem;font-size:1.05rem;font-weight:750;color:#283d32;margin:.15rem 0 .5rem;}
.pi-stepno {display:inline-grid;place-items:center;background:#e9f3ec;color:__GREEN__;border-radius:9px;width:33px;height:33px;flex-shrink:0;}
.pi-preview {background:#f4f8f4;border:1px solid #e2ece3;border-radius:12px;padding:14px 17px;color:#31483a;}
.pi-small-note {font-size:.86rem;color:#708075;}
.pi-main-title {font-size:2rem;font-weight:800;color:#073c30;margin:1.5rem 0 1rem;}
.pi-desc {font-size:1rem;color:#25352f;margin-bottom:1rem;}
.pi-card-title {display:flex;align-items:center;gap:.65rem;font-size:1.16rem;font-weight:780;color:#103b30;min-height:3.6rem;}
.pi-circle {display:inline-grid;place-items:center;background:#e2f0e1;border-radius:100%;width:2.8rem;height:2.8rem;flex-shrink:0;font-size:1.35rem;}
.pi-card-desc {min-height:3.9rem;font-size:.96rem;color:#293a31;margin:.8rem 0 1rem;}
</style>
""".replace("__GREEN__", GREEN)
    st.markdown(css, unsafe_allow_html=True)


def _nav(page):
    st.session_state["pi_page"] = page
    st.session_state.pop("pi_preview", None)


def _choose():
    st.markdown('<div class="pi-main-title">プログラムを改善しよう</div>', unsafe_allow_html=True)
    st.markdown('<p class="pi-desc">AIの診断結果に対するアドバイスを、より分かりやすく、役に立つものにしてみましょう。</p>', unsafe_allow_html=True)
    st.write("")
    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">①</span> アドバイスの内容を改善する</div>', unsafe_allow_html=True)
            st.markdown('<p class="pi-card-desc">アドバイスの文章を、より具体的で分かりやすくします。</p>', unsafe_allow_html=True)
            if st.button("① 内容を改善する  ❯", type="primary", use_container_width=True, key="pi_open_advice"):
                _nav("advice")
                st.rerun()
    with right:
        with st.container(border=True):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">②</span> 条件分岐を改善する</div>', unsafe_allow_html=True)
            st.markdown('<p class="pi-card-desc">植物の状態に応じて、表示するアドバイスを変えます。</p>', unsafe_allow_html=True)
            if st.button("② 条件分岐を改善する  ❯", type="primary", use_container_width=True, key="pi_open_condition"):
                _nav("conditions")
                st.rerun()


def _back():
    st.write("")
    st.divider()
    if st.button("‹ 改善方法を選ぶ画面に戻る", type="tertiary", key="pi_back"):
        _nav("choose")
        st.rerun()


def _show_advice():
    st.title("アドバイスの内容を改善する")
    st.caption("診断結果に対するアドバイスを、より具体的で分かりやすい文章にしましょう。")
    st.markdown('<div class="pi-step"><span class="pi-stepno">1</span>改善する診断結果を選ぼう</div>', unsafe_allow_html=True)
    selected = st.selectbox("診断結果", list(EXAMPLES), format_func=lambda x: f"{x}（{EXAMPLES[x]['group']}）", key="pi_advice_selected")
    st.markdown('<div class="pi-preview"><span class="pi-small-note">現在のアドバイス</span><br>' + html.escape(EXAMPLES[selected]["advice"]) + '</div>', unsafe_allow_html=True)
    st.write("")
    st.divider()
    st.markdown('<div class="pi-step"><span class="pi-stepno">2</span>アドバイスを書き換えよう</div>', unsafe_allow_html=True)
    revised = st.text_area("改善後のアドバイス", value=EXAMPLES[selected]["advice"], height=115, key="pi_advice_text_"+selected)
    st.write("")
    st.divider()
    st.markdown('<div class="pi-step"><span class="pi-stepno">3</span>改善した結果を確認しよう</div>', unsafe_allow_html=True)
    if st.button("▶ 表示を確認する", type="primary", use_container_width=True, key="pi_advice_run"):
        st.session_state["pi_advice_preview"] = (selected, revised)
    if "pi_advice_preview" in st.session_state:
        result, advice = st.session_state["pi_advice_preview"]
        with st.container(border=True):
            st.markdown("**🌿 AI診断結果（表示例）**")
            st.caption(f"診断：{result}")
            st.markdown("**栽培アドバイス**")
            st.write(advice)
        st.caption("※ 学習用の表示例です。本番のアプリやAIモデルは変更しません。")
    _back()


def _show_conditions():
    st.title("条件分岐を改善する")
    st.caption("植物の状態に応じて、表示するアドバイスを変えてみましょう。")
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

    _back()


def show():
    """app.py 側の program_improvement.show() から呼び出す。"""
    _apply_styles()
    page = st.session_state.get("pi_page", "choose")
    if page == "advice":
        _show_advice()
    elif page == "conditions":
        _show_conditions()
    else:
        _choose()


if __name__ == "__main__":
    st.set_page_config(page_title="プログラムを改善しよう | AI生育診断アプリ", page_icon="🌱", layout="centered")
    show()
