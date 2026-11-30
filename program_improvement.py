import streamlit as st

st.set_page_config(page_title="プログラムを改善しよう | AI生育診断アプリ", page_icon="🌱", layout="centered")

GREEN = "#3D8162"
st.markdown(f"""
<style>
:root{{--green:{GREEN};}}
.block-container {{max-width:840px;padding-top:1.8rem;padding-bottom:4rem;}}
html, body, [class*="css"] {{font-family:'Noto Sans JP','Hiragino Kaku Gothic ProN','Yu Gothic',sans-serif;}}
h1 {{font-size:1.8rem !important;font-weight:750 !important;color:#243b30;letter-spacing:.01em;}}
h2, h3 {{color:#263d32;}}
[data-testid="stAppViewContainer"] {{background:#fbfcfa;}}
[data-testid="stVerticalBlockBorderWrapper"] {{border-color:#e4eae4 !important; border-radius:16px !important; background:#fff;}}
.stButton>button[kind="primary"] {{background:{GREEN};border-color:{GREEN};color:white;border-radius:30px;font-weight:700;}}
.stButton>button {{border-radius:30px;}}
header[data-testid="stHeader"]{{background:transparent;}}
.small-note {{font-size:.86rem;color:#708075;}}
.brand {{color:{GREEN};font-size:1.1rem;font-weight:800; padding:.3rem 0 .4rem;}}
.step {{display:flex;align-items:center;gap:.65rem;font-size:1.05rem;font-weight:750;color:#283d32;margin:.15rem 0 .5rem;}}
.stepno {{display:inline-grid;place-items:center;background:#e9f3ec;color:{GREEN};border-radius:9px;width:33px;height:33px;flex-shrink:0;}}
.preview {{background:#f4f8f4;border:1px solid #e2ece3;border-radius:12px;padding:14px 17px;color:#31483a;}}
.code-note {{background:#f6f8f6;border-radius:10px;padding:14px;font-size:.9rem;}}
hr {{border-color:#e6ebe6;}}
</style>
""", unsafe_allow_html=True)

EXAMPLES = {
    "葉が重なっている": {"group":"全体", "advice":"葉に日光が当たるようにしましょう。"},
    "誘引必要": {"group":"全体", "advice":"株が倒れ気味なため、誘引をしましょう。"},
    "黄化": {"group":"葉", "advice":"葉の色や水やりの状況を確認しましょう。"},
    "白斑点": {"group":"葉", "advice":"葉の表面や裏側の状態を確認しましょう。"},
    "収穫間近": {"group":"実", "advice":"実の色を確認し、収穫の時期を判断しましょう。"},
}

st.markdown('<div class="brand">🌱 AI生育診断アプリ <span style="color:#93a299;font-size:.73rem;font-weight:500;margin-left:8px;">学習用</span></div>',unsafe_allow_html=True)
st.divider()
st.title("プログラムを改善しよう")
st.caption("診断結果に合った、より具体的なアドバイスを出せるプログラムに改善しましょう。")
st.write("")

st.markdown('<div class="step"><stepno>1</stepno>改善する診断結果を選ぼう</div>',unsafe_allow_html=True)
st.write("どのような診断結果が出たときのアドバイスを改善しますか？")
labels = list(EXAMPLES)
selected = st.selectbox("診断結果", labels, format_func=lambda x:f"{x}（{EXAMPLES[x]['group']}）")

st.write("")
st.divider()
st.markdown('<div class="step"><stepno>2</stepno>プログラムを改善しよう</div>',unsafe_allow_html=True)
st.write("診断結果だけでなく、**観察した様子**も条件にして、アドバイスを出し分けてみましょう。")
st.markdown(f'<div class="preview"><span class="small-note">現在のアドバイス</span><br>{EXAMPLES[selected]["advice"]}</div>', unsafe_allow_html=True)
st.write("")

condition = st.selectbox("追加する条件", ["水やりの回数", "土の表面", "日当たり", "追加条件なし"])
OPTIONS = {
    "水やりの回数": ["毎日2回以上", "週1回以下"],
    "土の表面": ["乾いている", "湿っている"],
    "日当たり": ["1日3時間以下", "1日8時間程度"],
    "追加条件なし": ["常に"],
}
comparison = st.selectbox("どのようなとき？", OPTIONS[condition])
def1 = "水やりや日当たりを確認し、育て方を見直しましょう。"
def2 = EXAMPLES[selected]["advice"]
key = f"{selected}|{condition}|{comparison}"
with st.container(border=True):
    st.markdown("**条件分岐の編集**")
    st.caption("条件に当てはまる場合と、当てはまらない場合で表示するアドバイスを設定します。")
    advice_if = st.text_area("条件に当てはまる場合", value=def1, height=94, key="yes_"+key)
    advice_else = st.text_area("条件に当てはまらない場合", value=def2, height=94, key="no_"+key)

source = (
    f'if 診断結果 == {selected!r}:\n'
    + (f'    if {condition!r} == {comparison!r}:\n' if condition != '追加条件なし' else '')
    + (f'        アドバイス = {advice_if!r}\n' if condition != '追加条件なし' else f'    アドバイス = {advice_if!r}\n')
    + (f'    else:\n        アドバイス = {advice_else!r}' if condition != '追加条件なし' else '')
)
with st.expander("変更したプログラム（Pythonの条件分岐）を見てみる"):
    st.code(source, language="python")
    st.caption("学習用のコード例です。実際のアプリへの反映には、診断結果や観察情報の変数との接続が必要です。")

st.write("")
st.divider()
st.markdown('<div class="step"><stepno>3</stepno>実行結果を確認しよう</div>',unsafe_allow_html=True)
st.write("観察情報を変えて、アドバイスがどう切り替わるか確かめましょう。")
observed = st.radio("試す条件", ["条件に当てはまる", "条件に当てはまらない"], horizontal=True, disabled=(condition=="追加条件なし"))
if st.button("▶ プログラムを実行する", type="primary", use_container_width=True):
    st.session_state["preview"] = (selected, condition, comparison, advice_if, advice_else, observed)
if "preview" in st.session_state:
    sel, cond, comp, a, b, obs = st.session_state["preview"]
    st.success("実行結果")
    with st.container(border=True):
        st.markdown("**🌿 AI診断結果（表示例）**")
        st.caption(f"診断：{sel}" + (f" ／ {cond}：{comp if obs == '条件に当てはまる' else '条件に当てはまらない状態'}" if cond != "追加条件なし" else ""))
        st.markdown("**栽培アドバイス**")
        st.write(a if (obs=="条件に当てはまる" or cond=="追加条件なし") else b)
    st.caption("※ 学習用の模擬実行です。写真をAIで再診断したり、本番のアプリを書き換えたりはしません。")

st.write("")
st.markdown('<div class="small-note" style="text-align:center;margin-top:1.3rem;">‹ ホームに戻る（本体アプリ組み込み時に接続）</div>',unsafe_allow_html=True)
