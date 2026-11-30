"""中学校技術科向け：条件分岐を生徒自身が編集する練習画面。

ここで編集した文字列は exec/eval せず、制限付きの Python AST として解釈します。
通常の診断結果・共有モデル・データベースには一切書き込みません。
"""
from __future__ import annotations

import ast

import streamlit as st


ORIGINAL_CODE = '''if ai_result == "葉が重なっている":
    advice = "葉に日光が当たるようにしましょう。"'''

STARTER_CODE = ORIGINAL_CODE
ALLOWED_VARS = {
    "ai_result": "AIの判定",
    "stem_fallen": "茎が倒れているか",
    "leaves_dense": "葉が密集しているか",
    "has_support": "支柱があるか",
    "enough_sunlight": "日当たりが十分か",
    "soil_state": "土の湿り具合",
    "leaf_spots": "白い斑点が見えるか",
    "fruit_color": "実の色",
}
MAX_CODE_CHARS = 3000
MAX_NODES = 90
MAX_NESTING = 5


class PracticeCodeError(ValueError):
    """編集できる範囲を超えたコード、または教材としての文法エラー。"""


def _validate_expr(expr: ast.expr) -> None:
    if isinstance(expr, ast.Name) and expr.id in ALLOWED_VARS:
        return
    if isinstance(expr, ast.Constant) and type(expr.value) is str and len(expr.value) <= 120:
        return
    if isinstance(expr, ast.Compare):
        if len(expr.ops) != 1 or len(expr.comparators) != 1:
            raise PracticeCodeError("比較には == または != を1つだけ使ってください。")
        if not isinstance(expr.ops[0], (ast.Eq, ast.NotEq)):
            raise PracticeCodeError("条件の比較には == または != を使ってください。")
        _validate_expr(expr.left)
        _validate_expr(expr.comparators[0])
        return
    if isinstance(expr, ast.BoolOp) and isinstance(expr.op, (ast.And, ast.Or)):
        if len(expr.values) > 4:
            raise PracticeCodeError("条件を一度に組み合わせすぎています。")
        for part in expr.values:
            _validate_expr(part)
        return
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        _validate_expr(expr.operand)
        return
    raise PracticeCodeError("条件式には用意された変数と ==・!=・and・or・not だけを使えます。")


def _validate_statements(statements: list[ast.stmt], depth: int = 0) -> None:
    if depth > MAX_NESTING:
        raise PracticeCodeError("if文の入れ子が深すぎます。")
    if not statements:
        raise PracticeCodeError("条件の後に処理を書いてください。")
    for statement in statements:
        if isinstance(statement, ast.If):
            _validate_expr(statement.test)
            _validate_statements(statement.body, depth + 1)
            if statement.orelse:
                _validate_statements(statement.orelse, depth + 1)
        elif isinstance(statement, ast.Assign):
            if (len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name)
                    or statement.targets[0].id != "advice"):
                raise PracticeCodeError("書き換えられる変数は advice だけです。")
            if not (isinstance(statement.value, ast.Constant)
                    and type(statement.value.value) is str
                    and len(statement.value.value) <= 240):
                raise PracticeCodeError("advice に入れる値は、240文字以内の文章にしてください。")
        elif isinstance(statement, ast.Pass):
            pass
        else:
            raise PracticeCodeError("この教材では if・elif・else と advice への代入だけを編集できます。")


def _parse_and_validate(code: str) -> ast.Module:
    if len(code) > MAX_CODE_CHARS:
        raise PracticeCodeError("コードが長すぎます。3000文字以内にしてください。")
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        line = exc.lineno or "?"
        raise PracticeCodeError(f"{line}行目の書き方を確認してください（コロン・字下げ・引用符など）。") from None
    if len(list(ast.walk(tree))) > MAX_NODES:
        raise PracticeCodeError("コードが複雑すぎます。条件分岐を短くしてください。")
    _validate_statements(tree.body)
    return tree


def _eval_expr(expr: ast.expr, values: dict[str, str]):
    if isinstance(expr, ast.Name):
        return values[expr.id]
    if isinstance(expr, ast.Constant):
        return expr.value
    if isinstance(expr, ast.Compare):
        left, right = _eval_expr(expr.left, values), _eval_expr(expr.comparators[0], values)
        return left == right if isinstance(expr.ops[0], ast.Eq) else left != right
    if isinstance(expr, ast.BoolOp):
        items = [_eval_expr(item, values) for item in expr.values]
        return all(items) if isinstance(expr.op, ast.And) else any(items)
    if isinstance(expr, ast.UnaryOp):
        return not _eval_expr(expr.operand, values)
    raise PracticeCodeError("対応していない条件式です。")


def _run_statements(statements: list[ast.stmt], values: dict[str, str], result: dict) -> None:
    for statement in statements:
        if isinstance(statement, ast.If):
            branch = statement.body if _eval_expr(statement.test, values) else statement.orelse
            if branch:
                _run_statements(branch, values, result)
        elif isinstance(statement, ast.Assign):
            result["advice"] = statement.value.value


def run_practice(code: str, values: dict[str, str]) -> str:
    """任意の Python を実行せず、許可した条件分岐だけを評価する。"""
    tree = _parse_and_validate(code)
    result: dict[str, str] = {"advice": ""}
    _run_statements(tree.body, values, result)
    return result["advice"]


# 教材用の初期アドバイス。実際の診断コードの文章と同一であることは未確認です。
# 実運用に合わせて書き換える場合は、この辞書を確認してください。
DIAGNOSIS_ITEMS = {
    "全体": {
        "良好": "順調に育っています。引き続き観察しましょう。",
        "葉が重なっている": "葉に日光が当たるようにしましょう。",
        "誘引必要": "株が倒れないように誘引しましょう。",
    },
    "葉": {
        "良好": "葉の様子を引き続き観察しましょう。",
        "白斑点": "白い斑点の広がりや葉の状態を確認しましょう。",
        "黄化": "葉が黄色くなっている原因を確認しましょう。",
        "葉先枯れ": "葉先の状態と栽培環境を確認しましょう。",
    },
    "実": {
        "成長途中": "実の大きさや色の変化を観察しましょう。",
        "成熟中": "実の色づき具合を観察しましょう。",
        "収穫間近": "実の色や熟し具合を確認して収穫を検討しましょう。",
    },
}
PREFIX = "practice_selector_v1"
MODES = ["コースを選ぶ", "① アドバイスの内容を改善", "② 条件分岐を改善"]


def _safe_code_string(s: str) -> str:
    # 文字列を Python の引用符付き文字列へ変換（改行や引用符も安全にエスケープ）。
    import json
    return json.dumps(s, ensure_ascii=False)


def _original(category: str, diagnosis: str) -> str:
    text = DIAGNOSIS_ITEMS[category][diagnosis]
    return f'if ai_result == {_safe_code_string(diagnosis)}:\n    advice = {_safe_code_string(text)}'


def _selected() -> tuple[str, str]:
    category = st.selectbox("診断する部分", list(DIAGNOSIS_ITEMS), key=f"{PREFIX}_category")
    diagnosis = st.selectbox("改善したい診断結果", list(DIAGNOSIS_ITEMS[category]), key=f"{PREFIX}_diagnosis_{category}")
    return category, diagnosis


def _state_key(mode: str, category: str, diagnosis: str, kind: str) -> str:
    return f"{PREFIX}_{kind}_{mode}_{category}_{diagnosis}"


def _go_home():
    st.session_state.page = "home"
    st.rerun()


def _test_values(diagnosis: str, advanced: bool) -> dict[str, str]:
    st.markdown("#### ④ 条件を設定して実行する")
    st.caption("AIの判定を選び、追加の観察情報を入力して、どう表示されるか試します。")
    other = "（別の判定で試す）"
    which = st.selectbox("AIの判定（テスト用）", [diagnosis, other], key=f"{PREFIX}_test_ai_{diagnosis}")
    if which == other:
        choices = [x for x in list(dict.fromkeys(k for group in DIAGNOSIS_ITEMS.values() for k in group)) if x != diagnosis]
        ai_result = st.selectbox("ほかの判定", choices, key=f"{PREFIX}_test_other_{diagnosis}")
    else:
        ai_result = diagnosis
    values = {"ai_result": ai_result, "stem_fallen": "いいえ", "leaves_dense": "いいえ",
              "has_support": "はい", "enough_sunlight": "はい", "soil_state": "普通",
              "leaf_spots": "いいえ", "fruit_color": "緑"}
    if advanced:
        st.caption("追加の観察情報（AIが自動で判定する項目ではありません）")
        left, right = st.columns(2)
        fields = [
            ("stem_fallen", "茎が倒れている", ["いいえ", "はい"]),
            ("leaves_dense", "葉が密集している", ["いいえ", "はい"]),
            ("has_support", "支柱がある", ["はい", "いいえ"]),
            ("enough_sunlight", "日当たりが十分", ["はい", "いいえ"]),
            ("soil_state", "土の湿り具合", ["普通", "乾いている", "湿っている"]),
            ("leaf_spots", "白い斑点が見える", ["いいえ", "はい"]),
            ("fruit_color", "実の色", ["緑", "黄", "赤"]),
        ]
        for i, (var, label, choices) in enumerate(fields):
            with (left if i % 2 == 0 else right):
                values[var] = st.selectbox(label, choices, key=f"{PREFIX}_input_{var}")
    return values


def _check_basic_for(code: str, original_code: str) -> None:
    tree = _parse_and_validate(code)
    base = _parse_and_validate(original_code)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.If):
        raise PracticeCodeError("初級では元の if 文を残して、文章だけを書き換えてください。")
    student, original = tree.body[0], base.body[0]
    if (ast.dump(student.test, include_attributes=False) != ast.dump(original.test, include_attributes=False)
            or len(student.body) != 1 or not isinstance(student.body[0], ast.Assign)
            or student.orelse):
        raise PracticeCodeError("初級では advice = の後の文章だけを書き換えましょう。")
    if not student.body[0].value.value.strip():
        raise PracticeCodeError("アドバイスの文章を入力してください。")


def _editor(mode: str) -> None:
    st.markdown("### " + ("① アドバイスの内容を改善する" if mode == "basic" else "② 条件分岐を改善する"))
    st.info("**改善する目的：** AIの判定に応じたアドバイスを、より具体的で役立つものにしよう。" if mode == "basic"
            else "**改善する目的：** 同じAI判定でも観察した状態が違えば、アドバイスを変えられるようにしよう。")
    st.markdown("#### ① どのアドバイスを改善する？")
    category, diagnosis = _selected()
    original_code = _original(category, diagnosis)
    st.caption(f"改善対象：{category} ／ {diagnosis}")
    st.markdown("#### ② 改善前のプログラムを確認する")
    st.code(original_code, language="python")
    st.caption("※ここに表示するアドバイスは教材用の初期例です。実際の診断画面の処理とはまだ連動していません。")
    st.markdown("#### ③ Pythonコードを自分で書き換える")
    code_key = _state_key(mode, category, diagnosis, "code")
    result_key = _state_key(mode, category, diagnosis, "result")
    st.session_state.setdefault(code_key, original_code)
    st.text_area("編集するPythonコード", key=code_key, height=170 if mode == "basic" else 270,
                 label_visibility="collapsed")
    if mode == "basic":
        with st.expander("ヒント：どこを書き換える？"):
            st.write('`advice = "..."` のダブルクォーテーション（`" "`）の中の文章だけを書き換えよう。')
            st.write("`if` や行の左の空白（字下げ）は、そのままにしてね。")
    else:
        with st.expander("ヒント：使える変数と条件分岐の書き方"):
            for variable, meaning in ALLOWED_VARS.items():
                st.write(f"`{variable}`：{meaning}")
            st.write("`==`、`!=`、`and`、`or`、`not` を使えます。")
            st.code(f'''if ai_result == {_safe_code_string(diagnosis)}:
    if soil_state == "乾いている":
        advice = "土が乾燥しているか確認しましょう。"
    else:
        advice = "ほかの栽培条件も確認しましょう。"''', language="python")
            st.caption("これは書き方の例です。コードは自動で作成・変更されません。")
    values = _test_values(diagnosis, mode == "advanced")
    if st.button("プログラムを実行する", type="primary", key=_state_key(mode, category, diagnosis, "run"), use_container_width=True):
        try:
            code = st.session_state[code_key]
            if mode == "basic":
                _check_basic_for(code, original_code)
            before = run_practice(original_code, values)
            after = run_practice(code, values)
            st.session_state[result_key] = {"before": before, "after": after, "values": values}
        except PracticeCodeError as exc:
            st.session_state[result_key] = None
            st.warning(f"プログラムを確認してください：{exc}")
    result = st.session_state.get(result_key)
    if result:
        st.markdown("#### ⑤ 改善前後のアドバイスを比較する")
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**改善前**")
                st.write(result["before"] or "（表示なし）")
        with right:
            with st.container(border=True):
                st.markdown("**改善後**")
                st.write(result["after"] or "（表示なし）")
        if result["before"] == result["after"]:
            st.caption("今回のテスト条件では、改善前後の表示が同じです。条件を変えて確かめてみよう。")
        else:
            st.caption("表示が変わりました。変更内容が植物の状態に合っているかも考えてみよう。")
    if st.button("この項目の編集内容を元に戻す", key=_state_key(mode, category, diagnosis, "reset")):
        st.session_state[code_key] = original_code
        st.session_state[result_key] = None
        st.rerun()
    st.caption("この画面は学習用です。変更内容は通常のAI診断、モデル、データベースには反映されません。")


def _render_style() -> None:
    """教材画面のカードと操作ボタンだけに適用する控えめな装飾。"""
    st.markdown("""
    <style>
    .practice-intro {font-size: 0.98rem; color: #50615a; margin: 0 0 1.55rem 0; line-height: 1.7;}
    .practice-card-title {color: #163d30; font-size: 1.24rem; font-weight: 700;
        line-height: 1.5; margin-bottom: 0.65rem;}
    .practice-number {display: inline-flex; align-items: center; justify-content: center;
        width: 2rem; height: 2rem; border-radius: 50%; background: #eaf3ed;
        margin-right: .55rem; font-weight: 700;}
    .practice-card-desc {font-size: .92rem; color: #52635b; line-height: 1.65;
        min-height: 3.1rem; margin: 0 0 1.15rem 0;}
    /* Streamlitのkeyから生じるクラス名を使い、このページの選択カードだけに限定 */
    .st-key-practice_card_basic, .st-key-practice_card_advanced {
        border: 1px solid #d6ded9 !important; border-radius: 14px !important;
        padding: 1.55rem 1.35rem 1.25rem !important;
        background: #fff !important;
    }
    .st-key-practice_card_basic button, .st-key-practice_card_advanced button {
        background: #176344 !important; border: 1px solid #176344 !important;
        color: #fff !important; border-radius: 9px !important;
        font-weight: 650 !important; min-height: 2.9rem !important;
    }
    .st-key-practice_card_basic button:hover, .st-key-practice_card_advanced button:hover {
        background: #104d35 !important; border-color: #104d35 !important;
    }
    </style>
    """, unsafe_allow_html=True)


def show() -> None:
    _render_style()
    st.markdown("## プログラムを改善しよう")
    st.markdown('<p class="practice-intro">AIの診断結果に対するアドバイスを、より分かりやすく、役に立つものにしてみましょう。</p>',
                unsafe_allow_html=True)

    mode_key = f"{PREFIX}_mode"
    if st.session_state.get(mode_key) not in MODES:
        st.session_state[mode_key] = MODES[0]
    mode = st.session_state[mode_key]

    if mode == MODES[0]:
        left, right = st.columns(2, gap="medium")
        with left:
            with st.container(border=True, key="practice_card_basic"):
                st.markdown("""<div class="practice-card-title"><span class="practice-number">①</span>アドバイスの内容を改善する</div>
                <p class="practice-card-desc">アドバイスの文章を、より具体的で分かりやすくします。</p>""",
                            unsafe_allow_html=True)
                if st.button("① 内容を改善する  ›", type="primary", use_container_width=True,
                             key=f"{PREFIX}_open_basic"):
                    st.session_state[mode_key] = MODES[1]
                    st.rerun()
        with right:
            with st.container(border=True, key="practice_card_advanced"):
                st.markdown("""<div class="practice-card-title"><span class="practice-number">②</span>条件分岐を改善する</div>
                <p class="practice-card-desc">植物の状態に応じて、表示するアドバイスを変えます。</p>""",
                            unsafe_allow_html=True)
                if st.button("② 条件分岐を改善する  ›", type="primary", use_container_width=True,
                             key=f"{PREFIX}_open_advanced"):
                    st.session_state[mode_key] = MODES[2]
                    st.rerun()
    else:
        left, right = st.columns(2, gap="small")
        with left:
            if st.button("① 内容の改善", type="primary" if mode == MODES[1] else "secondary",
                         use_container_width=True, key=f"{PREFIX}_nav_basic"):
                st.session_state[mode_key] = MODES[1]
                st.rerun()
        with right:
            if st.button("② 条件分岐の改善", type="primary" if mode == MODES[2] else "secondary",
                         use_container_width=True, key=f"{PREFIX}_nav_advanced"):
                st.session_state[mode_key] = MODES[2]
                st.rerun()
        _editor("basic" if mode == MODES[1] else "advanced")

    st.markdown(" ")
    if st.button("← " + ("ホームに戻る" if mode == MODES[0] else "コース選択に戻る"),
                 type="secondary", key=f"{PREFIX}_back"):
        if mode == MODES[0]:
            _go_home()
        else:
            st.session_state[mode_key] = MODES[0]
            st.rerun()
