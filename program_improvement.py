"""AI生育診断アプリ：生徒用プログラム改善画面。

app.py から program_improvement.show() で呼び出します。
学習用の模擬実行で、本番の診断・保存データには影響しません。
"""

import html
import ast
import streamlit as st

GREEN = "#3D8162"
VERSION = "2026-12-02-editor-v6"  # 公開画面で反映確認するための識別子

# 現行 app.py の ADVICE_RULES にある分類名・文面を基にした教材用初期値。
# AIモデルの実際の分類名を変える場合は、この辞書も合わせて更新する。
ADVICE = {
    "全体": {
        "良好": "今の育て方を続けながら、株の成長を観察しましょう。",
        "葉が重なっている": "葉全体に日光が当たるように、茎の位置や葉の重なりを確認しましょう。",
        "誘引必要": "株を安定させるために、茎を強く締め付けないように注意しながら、支柱に固定しましょう。",
    },
    "葉": {
        "良好": "葉の色や数の変化を観察しながら、今の育て方を続けましょう。",
        "白い斑点が見られる": "葉の表と裏を確認し、白い斑点が広がっていないか観察しましょう。",
        "葉が黄色い": "土の湿り具合や肥料の記録を確認し、葉が黄色くなった原因を考えましょう。",
        "葉が淡い黄緑色": "土が湿りすぎていないか確認し、水やりの回数を見直しましょう。",
        "しおれている": "土の乾き具合を確認し、乾燥していたら水をあげましょう。",
        "葉が濃い緑色": "肥料を与えすぎていないか、これまでの記録を確認しましょう。",
        "虫食い": "葉の裏や茎を観察し、虫がいないか確認しましょう。",
        "順調": "この調子で育てながら、葉の成長を観察しましょう。",
        "正常": "この調子で育てながら、葉の成長を観察しましょう。",
        "好調": "この調子で育てながら、葉の成長を観察しましょう。",
        "要注意": "葉の色や形、土の状態を確認し、気になる変化を探しましょう。",
    },
    "実": {
        "成長途中": "実の大きさや色の変化を観察しましょう。",
        "成熟中": "実の色の変化を観察しましょう。",
        "収穫間近": "実の色を確認し、収穫に適した状態か観察しましょう。",
    },
}

# ②は以前の画面を保持する。
EXAMPLES = {
    "葉が重なっている": {"group": "全体", "advice": "葉に日光が当たるようにしましょう。"},
    "誘引必要": {"group": "全体", "advice": "株が倒れ気味なため、誘引をしましょう。"},
    "葉が黄色い": {"group": "葉", "advice": "葉の色や水やりの状況を確認しましょう。"},
    "白い斑点が見られる": {"group": "葉", "advice": "葉の表面や裏側の状態を確認しましょう。"},
    "収穫間近": {"group": "実", "advice": "実の色を確認し、収穫の時期を判断しましょう。"},
}
OPTIONS = {
    "水やりの回数": ["毎日2回以上", "週1回以下"],
    "土の表面": ["乾いている", "湿っている"],
    "日当たり": ["1日3時間以下", "1日8時間程度"],
    "追加条件なし": ["常に"],
}


def _styles():
    # CSS は f-string ではなく通常の文字列を使用する（{} の NameError 防止）。
    css = """
<style>
.pi-title {font-size:1.65rem;font-weight:800;color:#163b30;margin:.3rem 0 .8rem;line-height:1.4}
.pi-step {font-size:1.05rem;font-weight:750;color:#233e31;margin:.6rem 0 .4rem}
.pi-circle {display:inline-grid;place-items:center;background:#e7f1e9;color:__GREEN__;border-radius:50%;width:2rem;height:2rem;margin-right:.55rem}
.pi-card-title {font-size:1.03rem;font-weight:760;color:#163b30;margin:0 0 .6rem}
.pi-card-desc {font-size:.9rem;color:#425249;min-height:2.8rem;line-height:1.5}
.pi-code-head {font-size:.82rem;color:#677b70;margin-bottom:.35rem}
.pi-code-line {font-family:Consolas,'Noto Sans Mono',monospace;font-size:.91rem;line-height:1.7;white-space:pre-wrap;color:#28352e}
.pi-note {font-size:.82rem;color:#68786d}
.st-key-pi_code_editor {background:#f6f8f7;border:1px solid #e0e9e1;border-radius:12px;padding:1rem .9rem}
.st-key-pi_code_editor [data-testid="stTextInput"] input {font-family:Consolas,'Noto Sans Mono',monospace;font-size:.9rem;border:1px solid #99bea8;border-radius:6px;min-height:2.15rem;padding:.3rem .55rem}
.st-key-pi_code_editor [data-testid="stTextInput"] {margin:0}
.st-key-pi_code_editor [data-testid="stVerticalBlock"] {gap:.35rem}
</style>
""".replace("__GREEN__", GREEN)
    css = css.replace('</style>', """
.st-key-pi_condition_code_editor {background:#f6f8f7;border:1px solid #e0e9e1;border-radius:12px;padding:1rem .9rem}
.st-key-pi_condition_code_editor [data-testid="stTextInput"] input {font-family:Consolas,monospace;font-size:.9rem;border:1px solid #99bea8;border-radius:6px}
.st-key-pi_condition_code_editor [data-testid="stVerticalBlock"] {gap:.3rem}
/* ② コード編集欄を読みやすくする。通常の textarea は構文色分け非対応。 */
div[class*="st-key-pi_free_code_"] textarea {
    font-family: Consolas, 'Noto Sans Mono CJK JP', 'Courier New', monospace !important;
    font-size: 17px !important;
    line-height: 1.8 !important;
    letter-spacing: 0.01em;
    color: #20382c !important;
    background: #fbfdfa !important;
    border: 1.5px solid #a8c9b4 !important;
    tab-size: 4;
}
div[class*="st-key-pi_free_code_"] textarea:focus {
    border-color: #3D8162 !important;
    box-shadow: 0 0 0 1px #3D8162 !important;
}
.st-key-pi_color_preview pre, .st-key-pi_color_preview code {
    font-size: 16px !important;
    line-height: 1.75 !important;
}
.st-key-pi_color_preview [data-testid="stCodeBlock"] {
    border: 1px solid #dce8df;
    border-radius: 10px;
}
</style>""")
    st.markdown(css, unsafe_allow_html=True)


def _nav(page):
    st.session_state["pi_page"] = page


def _back():
    st.write("")
    if st.button("‹ 改善方法を選ぶ画面に戻る", key="pi_back"):
        _nav("choose")
        st.rerun()


def _choose():
    st.markdown('<div class="pi-title">プログラムを改善しよう</div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">①</span>アドバイスの内容を改善する</div>', unsafe_allow_html=True)
            st.markdown('<div class="pi-card-desc">アドバイスの文章を、より具体的で分かりやすくします。</div>', unsafe_allow_html=True)
            if st.button("① 内容を改善する  ›", type="primary", use_container_width=True, key="pi_open_advice"):
                _nav("advice")
                st.rerun()
    with right:
        with st.container(border=True):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">②</span>条件分岐を改善する</div>', unsafe_allow_html=True)
            st.markdown('<div class="pi-card-desc">植物の状態に応じて、表示するアドバイスを変えます。</div>', unsafe_allow_html=True)
            if st.button("② 条件分岐を改善する  ›", type="primary", use_container_width=True, key="pi_open_condition"):
                _nav("conditions")
                st.rerun()


def _line(code):
    st.markdown('<div class="pi-code-line">' + html.escape(code) + '</div>', unsafe_allow_html=True)


def _format_code(variable, labels, texts):
    lines = []
    for i, label in enumerate(labels):
        prefix = "if" if i == 0 else "elif"
        lines.append(f'{prefix} {variable} == {label!r}:')
        lines.append(f'    advice = {texts[label]!r}')
    lines += ['else:', '    advice = "診断結果に対応するアドバイスが未設定です。"', 'print(advice)']
    return "\n".join(lines)


def _show_advice():
    st.markdown('<div class="pi-title">アドバイスの内容を改善する</div>', unsafe_allow_html=True)
    st.caption("プログラム編集版｜標準モデル・改善モデル／全体・葉・実")
    st.markdown('<div class="pi-step"><span class="pi-circle">1</span>改善するモデルを選ぼう</div>', unsafe_allow_html=True)
    source = st.radio("使用するモデル", ["標準モデル", "改善したモデル"], horizontal=True, key="pi_advice_source")
    model = st.radio("モデルの種類", ["全体", "葉", "実"], horizontal=True, key="pi_advice_category")

    if source == "改善したモデル":
        st.info("改善したモデルのアドバイスを試す画面です。登録済みモデルの自動取得はまだ接続されていないため、現在は標準モデルの分類名を使います。")

    labels = list(ADVICE[model])
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}[model]
    st.markdown('<div class="pi-step"><span class="pi-circle">2</span>プログラムを書き換えよう</div>', unsafe_allow_html=True)
    st.caption("モデルのすべての分類を表示しています。緑の枠内の文章だけ書き換えられます。")

    edits = {}
    with st.container(key="pi_code_editor"):
        st.markdown('<div class="pi-code-head">Python ｜ 条件分岐（学習用）</div>', unsafe_allow_html=True)
        for i, label in enumerate(labels):
            prefix = "if" if i == 0 else "elif"
            _line(f'{prefix} {variable} == "{label}":')
            # コードのインデントに合わせて短い固定文字列と入力欄を同じ行に表示。
            a, b = st.columns([1.3, 5.3], vertical_alignment="center", gap="small")
            with a:
                _line('    advice = "')
            with b:
                edits[label] = st.text_input(
                    f"{label} のアドバイス",
                    value=ADVICE[model][label],
                    label_visibility="collapsed",
                    key=f"pi_edit_{source}_{model}_{i}",
                )
        _line('else:')
        _line('    advice = "診断結果に対応するアドバイスが未設定です。"')
        _line('print(advice)')

    with st.expander("書き換え後のPythonプログラム全体を見る"):
        st.code(_format_code(variable, labels, edits), language="python")
    st.caption("※ 表示されているのは、本体アプリのアドバイス処理を if / elif / else に置き換えた学習用コードです。")

    st.markdown('<div class="pi-step"><span class="pi-circle">3</span>実行して比較しよう</div>', unsafe_allow_html=True)
    test_label = st.selectbox("試す診断結果", labels, key=f"pi_test_label_{source}_{model}")
    if st.button("▶ プログラムを実行する", type="primary", use_container_width=True, key="pi_execute_advice"):
        if not all(s.strip() for s in edits.values()):
            st.error("空欄のアドバイスがあります。文章を入力してください。")
        else:
            st.session_state["pi_comparison"] = (source, model, test_label, ADVICE[model][test_label], edits[test_label])
    data = st.session_state.get("pi_comparison")
    if data and data[:3] == (source, model, test_label):
        _, _, _, before, after = data
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**変更前**")
                st.write(before)
        with right:
            with st.container(border=True):
                st.markdown("**変更後**")
                st.write(after)
        st.caption("実行結果は文字列を選ぶ模擬動作です。本体のAI診断・他の利用者のアドバイスは変更しません。")
    _back()


def _condition_template(model):
    """元の分類・アドバイスを含む、編集可能なPythonテンプレート。"""
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}[model]
    return _format_code(variable, list(ADVICE[model]), ADVICE[model])


def _validate_and_run_code(code, variable, test_value):
    """学習用コードを安全な構文に限定して解釈する。exec/evalは使わない。"""
    if len(code) > 16000:
        raise ValueError("プログラムが長すぎます（16,000文字以内）。")
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as error:
        raise ValueError(f"{error.lineno}行目にPythonの書き方の誤りがあります。") from error
    if len(list(ast.walk(tree))) > 400:
        raise ValueError("プログラムが複雑すぎます。")

    def check_test(node):
        return (isinstance(node, ast.Compare)
                and isinstance(node.left, ast.Name) and node.left.id == variable
                and len(node.ops) == 1
                and isinstance(node.ops[0], (ast.Eq, ast.NotEq))
                and len(node.comparators) == 1
                and isinstance(node.comparators[0], ast.Constant)
                and isinstance(node.comparators[0].value, str))

    def check_assign(node):
        return (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "advice"
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str))

    def check_chain(node):
        count = 0
        while isinstance(node, ast.If):
            count += 1
            if count > 30 or not check_test(node.test):
                raise ValueError("条件は選択したモデルの結果を == または != で比較してください。")
            if len(node.body) != 1 or not check_assign(node.body[0]):
                raise ValueError('各条件の中には advice = "文章" を1つ書いてください。')
            node = node.orelse[0] if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If) else node.orelse
        if node and (not isinstance(node, list) or len(node) != 1 or not check_assign(node[0])):
            raise ValueError('else の中には advice = "文章" を書いてください。')

    if len(tree.body) not in (1, 2) or not isinstance(tree.body[0], ast.If):
        raise ValueError("if / elif / else の条件分岐から始めてください。")
    if len(tree.body) == 2:
        output = tree.body[1]
        if not (isinstance(output, ast.Expr) and isinstance(output.value, ast.Call)
                and isinstance(output.value.func, ast.Name)
                and output.value.func.id == "print"
                and len(output.value.args) == 1
                and isinstance(output.value.args[0], ast.Name)
                and output.value.args[0].id == "advice"
                and not output.value.keywords):
            raise ValueError("最後には print(advice) を書いてください。")
    check_chain(tree.body[0])

    node = tree.body[0]
    while isinstance(node, ast.If):
        cond = node.test
        matched = test_value == cond.comparators[0].value
        if isinstance(cond.ops[0], ast.NotEq):
            matched = not matched
        if matched:
            return node.body[0].value.value
        node = node.orelse[0] if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If) else node.orelse
    if isinstance(node, list) and node:
        return node[0].value.value
    return "（この診断結果ではアドバイスが設定されませんでした）"


def _show_conditions():
    """② 条件分岐は、初期コード入りの単一エディタで自由に編集する。"""
    st.markdown('<div class="pi-title">条件分岐を改善する</div>', unsafe_allow_html=True)
    st.markdown('<div class="pi-step"><span class="pi-circle">1</span>改善するモデルを選ぼう</div>', unsafe_allow_html=True)
    source = st.radio("使用するモデル", ["標準モデル", "改善したモデル"],
                      horizontal=True, key="pi_condition_source")
    model = st.radio("モデルの種類", ["全体", "葉", "実"],
                     horizontal=True, key="pi_condition_category")
    if source == "改善したモデル":
        st.info("改善モデルの登録データとは未接続です。現在は標準モデルの分類を使った学習用の編集です。")

    labels = list(ADVICE[model])
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}[model]
    st.markdown('<div class="pi-step"><span class="pi-circle">2</span>プログラムを書き換えよう</div>', unsafe_allow_html=True)
    st.caption("最初から入っているPythonを自由に書き換えられます。条件の追加・変更、アドバイスの変更を試しましょう。")
    editor_key = f"pi_free_code_{source}_{model}"
    if editor_key not in st.session_state:
        st.session_state[editor_key] = _condition_template(model)
    title_col, reset_col = st.columns([3.5, 1.65], vertical_alignment="center")
    with title_col:
        st.markdown("**Python ｜ 条件分岐（自由編集）**")
    with reset_col:
        if st.button("↺ 元のテンプレートに戻す", use_container_width=True,
                     key=f"pi_reset_condition_{source}_{model}"):
            st.session_state[editor_key] = _condition_template(model)
            st.session_state.pop("pi_condition_comparison", None)
            st.rerun()
    st.text_area(
        "Pythonコード", key=editor_key, height=470, label_visibility="collapsed",
        help="この枠の内容はすべて編集できます。元に戻すと、現在の編集内容は失われます。",
    )
    code = st.session_state[editor_key]
    with st.container(key="pi_color_preview"):
        st.markdown("**色分けして確認する**")
        st.caption("編集内容をPythonの色分けで表示します。編集は上の枠で行ってください。")
        st.code(code, language="python", line_numbers=True)
    st.caption("学習用の模擬実行です。対応する構文は if / elif / else、== / !=、advice への文字列代入、print(advice) です。")

    st.markdown('<div class="pi-step"><span class="pi-circle">3</span>実行して比較しよう</div>', unsafe_allow_html=True)
    test_label = st.selectbox("試す診断結果", labels, key=f"pi_cond_test_{source}_{model}")
    if st.button("▶ プログラムを実行する", type="primary", use_container_width=True,
                 key="pi_execute_condition"):
        try:
            result = _validate_and_run_code(code, variable, test_label)
        except ValueError as error:
            st.session_state.pop("pi_condition_comparison", None)
            st.error(str(error))
        else:
            st.session_state["pi_condition_comparison"] = (
                source, model, test_label, code, ADVICE[model][test_label], result)
    data = st.session_state.get("pi_condition_comparison")
    if data and data[:4] == (source, model, test_label, code):
        before, after = data[4], data[5]
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**変更前**")
                st.write(before)
        with right:
            with st.container(border=True):
                st.markdown("**変更後**")
                st.write(after)
        st.caption("安全な範囲で条件分岐を再現した模擬実行です。他の利用者や本体アプリには反映しません。")
    _back()


def show():
    """app.py から program_improvement.show() を呼び出す入口。"""
    _styles()
    # 表示されれば、GitHubにアップロードした新版が読み込まれています。
    st.markdown(f'<div style="text-align:right;font-size:.7rem;color:#91a39a;">画面版 {VERSION}</div>', unsafe_allow_html=True)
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
