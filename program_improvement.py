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


# 練習状態は利用者のStreamlitセッション内だけに保持します。
BEGINNER_KEY = "practice_basic_code_v3"
ADVANCED_KEY = "practice_advanced_code_v3"
MODE_KEY = "practice_mode_v3"
STAGE_PICKER_KEY = "practice_stage_picker_v4"
PENDING_STAGE_KEY = "practice_pending_stage_v4"
STAGE_OPTIONS = ["コースを選ぶ", "① アドバイスの内容を改善", "② 条件分岐を改善"]


def _setup() -> None:
    defaults = {
        MODE_KEY: "menu",
        STAGE_PICKER_KEY: STAGE_OPTIONS[0],
        BEGINNER_KEY: ORIGINAL_CODE,
        ADVANCED_KEY: ORIGINAL_CODE,
        "practice_basic_output_v3": None,
        "practice_advanced_output_v3": None,
        "practice_ai_result_v3": "葉が重なっている",
        "practice_stem_v3": "いいえ",
        "practice_dense_v3": "いいえ",
        "practice_support_v3": "いいえ",
        "practice_sun_v3": "はい",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _clear_results() -> None:
    st.session_state["practice_basic_output_v3"] = None
    st.session_state["practice_advanced_output_v3"] = None


def _switch(mode: str) -> None:
    st.session_state[MODE_KEY] = mode
    # ラジオ表示中のキーは直接変更できないため、再描画後に反映する。
    st.session_state[PENDING_STAGE_KEY] = {"menu": STAGE_OPTIONS[0], "basic": STAGE_OPTIONS[1], "advanced": STAGE_OPTIONS[2]}[mode]
    _clear_results()
    st.rerun()


def _go_home() -> None:
    st.session_state.page = "home"
    st.rerun()


def _values() -> dict[str, str]:
    return {
        "ai_result": st.session_state.practice_ai_result_v3,
        "stem_fallen": st.session_state.practice_stem_v3,
        "leaves_dense": st.session_state.practice_dense_v3,
        "has_support": st.session_state.practice_support_v3,
        "enough_sunlight": st.session_state.practice_sun_v3,
    }


def _reset_code(key: str) -> None:
    st.session_state[key] = ORIGINAL_CODE
    _clear_results()


def _check_basic(code: str) -> None:
    """初級はアドバイス文の変更だけ許可。条件や構造は固定。"""
    tree = _parse_and_validate(code)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.If):
        raise PracticeCodeError("初級では、元の if 文を残してアドバイス文を書き換えてください。")
    clause = tree.body[0]
    original = _parse_and_validate(ORIGINAL_CODE).body[0]
    if (ast.dump(clause.test, include_attributes=False)
            != ast.dump(original.test, include_attributes=False)
            or len(clause.body) != 1
            or not isinstance(clause.body[0], ast.Assign)
            or clause.orelse):
        raise PracticeCodeError("初級では advice = の後の文章だけを書き換えましょう。")
    if not clause.body[0].value.value.strip():
        raise PracticeCodeError("アドバイス文を入力してください。")


def _header() -> None:
    st.markdown('''<style>
    .program-title{font-size:clamp(24px,3vw,32px);font-weight:800;color:#193c2b;margin:3px 0 6px}
    .program-sub{font-size:14px;color:#607168;margin-bottom:13px}
    .st-key-practice_mode_basic_v3 button,.st-key-practice_mode_advanced_v3 button,
    .st-key-practice_basic_run_v3 button,.st-key-practice_advanced_run_v3 button
    {background:#2d914e!important;color:#fff!important;border:1px solid #2d914e!important;border-radius:9px!important}
    .st-key-practice_back_v3 button,.st-key-practice_menu_v3 button
    {background:transparent!important;color:#7b8580!important;border:0!important;box-shadow:none!important}
    </style><div class="program-title">プログラムを改善しよう</div>''', unsafe_allow_html=True)


def _menu() -> None:
    st.markdown('<div class="program-sub">取り組む活動を選んでください。</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("### ① アドバイスの内容を改善する")
        st.write("プログラムの一部を書き換えて、表示するアドバイスを変更します。")
        st.code(ORIGINAL_CODE, language="python")
        if st.button("内容の改善へ", key="practice_mode_basic_v3", use_container_width=True):
            _switch("basic")
    with st.container(border=True):
        st.markdown("### ② 条件分岐を改善する")
        st.write("if・else などを自分で書き、植物の状態に応じてアドバイスを変えます。")
        st.code('''if ai_result == "葉が重なっている":
    if stem_fallen == "はい":
        advice = "支柱を確認しましょう。"
    else:
        advice = "葉の重なりを確認しましょう。"''', language="python")
        if st.button("条件分岐の改善へ", key="practice_mode_advanced_v3", use_container_width=True):
            _switch("advanced")
    if st.button("← 1ページ前に戻る", key="practice_back_v3"):
        _go_home()


def _test_inputs(advanced: bool) -> None:
    st.markdown("#### ③ 条件を設定して実行する")
    st.selectbox("AIの判定（練習用）", ["葉が重なっている", "良好", "誘引必要"],
                 key="practice_ai_result_v3", on_change=_clear_results)
    if advanced:
        c1, c2 = st.columns(2)
        with c1:
            st.radio("茎が倒れている", ["はい", "いいえ"], horizontal=True,
                     key="practice_stem_v3", on_change=_clear_results)
            st.radio("葉が密集している", ["はい", "いいえ"], horizontal=True,
                     key="practice_dense_v3", on_change=_clear_results)
        with c2:
            st.radio("支柱がある", ["はい", "いいえ"], horizontal=True,
                     key="practice_support_v3", on_change=_clear_results)
            st.radio("日当たりが十分", ["はい", "いいえ"], horizontal=True,
                     key="practice_sun_v3", on_change=_clear_results)


def _result(output_key: str) -> None:
    result = st.session_state.get(output_key)
    if result is None:
        return
    st.markdown("#### ④ 改善前後を比較する")
    col1, col2 = st.columns(2, gap="medium")
    for col, name, result_key in ((col1, "改善前", "original"), (col2, "改善後", "improved")):
        with col:
            with st.container(border=True):
                st.markdown(f"**{name}**")
                value = result[result_key]
                if value:
                    st.write(value)
                else:
                    st.caption("この条件ではアドバイスが表示されません。")


def _common_footer() -> None:
    st.caption("編集内容はこの練習画面だけに適用されます。通常の診断には反映されません。")
    if st.button("← 1ページ前に戻る", key="practice_back_v3"):
        _switch("menu")


def _basic() -> None:
    st.markdown("### ① アドバイスの内容を改善する")
    st.caption("まずは、プログラムの中のアドバイス文だけを自分で書き換えてみよう。")
    st.markdown("#### ① 改善前のプログラム")
    st.code(ORIGINAL_CODE, language="python")
    st.markdown("#### ② アドバイス文を書き換える")
    st.text_area("Pythonコード", key=BEGINNER_KEY, height=150,
                 label_visibility="collapsed", on_change=_clear_results)
    with st.expander("ヒント：どこを書き換える？"):
        st.write('`advice = "..."` の **" " の中の文章**だけを書き換えましょう。')
        st.write("`if` と字下げ（行の左の空白）はそのままにしてください。")
    _test_inputs(advanced=False)
    if st.button("プログラムを実行する", key="practice_basic_run_v3", use_container_width=True):
        try:
            code = st.session_state[BEGINNER_KEY]
            _check_basic(code)
            st.session_state["practice_basic_output_v3"] = {
                "original": run_practice(ORIGINAL_CODE, _values()),
                "improved": run_practice(code, _values()),
            }
        except PracticeCodeError as exc:
            st.session_state["practice_basic_output_v3"] = None
            st.warning(f"プログラムを確認してください：{exc}")
    _result("practice_basic_output_v3")
    if st.button("編集内容を元に戻す", key="practice_basic_reset_v3"):
        _reset_code(BEGINNER_KEY)
        st.rerun()
    _common_footer()


def _advanced() -> None:
    st.markdown("### ② 条件分岐を改善する")
    st.caption("条件を追加・変更して、植物の状態に合わせたアドバイスを考えよう。")
    st.markdown("#### ① 改善前のプログラム")
    st.code(ORIGINAL_CODE, language="python")
    st.markdown("#### ② 条件分岐を自分で書き換える")
    st.text_area("Pythonコード", key=ADVANCED_KEY, height=230,
                 label_visibility="collapsed", on_change=_clear_results)
    with st.expander("使える変数と書き方のヒント"):
        st.markdown("`ai_result`：AIの判定結果")
        st.markdown("`stem_fallen`：茎が倒れているか（はい／いいえ）")
        st.markdown("`leaves_dense`：葉が密集しているか（はい／いいえ）")
        st.markdown("`has_support`：支柱があるか（はい／いいえ）")
        st.markdown("`enough_sunlight`：日当たりが十分か（はい／いいえ）")
        st.write("条件には `==`、`!=`、`and`、`or`、`not` が使えます。")
        st.code('''if ai_result == "葉が重なっている":
    if stem_fallen == "はい":
        advice = "支柱を確認しましょう。"
    else:
        advice = "葉の重なりを確認しましょう。"''', language="python")
        st.caption("見本です。編集欄のコードは自動変更されません。")
    _test_inputs(advanced=True)
    if st.button("プログラムを実行する", key="practice_advanced_run_v3", use_container_width=True):
        try:
            st.session_state["practice_advanced_output_v3"] = {
                "original": run_practice(ORIGINAL_CODE, _values()),
                "improved": run_practice(st.session_state[ADVANCED_KEY], _values()),
            }
        except PracticeCodeError as exc:
            st.session_state["practice_advanced_output_v3"] = None
            st.warning(f"プログラムを確認してください：{exc}")
    _result("practice_advanced_output_v3")
    if st.button("編集内容を元に戻す", key="practice_advanced_reset_v3"):
        _reset_code(ADVANCED_KEY)
        st.rerun()
    _common_footer()


def show() -> None:
    _setup()
    _header()
    pending_stage = st.session_state.pop(PENDING_STAGE_KEY, None)
    if pending_stage in STAGE_OPTIONS:
        st.session_state[STAGE_PICKER_KEY] = pending_stage
    # コース選択を常時表示。過去の画面状態が残っていても切り替え可能にする。
    st.radio(
        "取り組む活動を選んでください",
        STAGE_OPTIONS,
        key=STAGE_PICKER_KEY,
        horizontal=True,
    )
    selection = st.session_state[STAGE_PICKER_KEY]
    mode = {STAGE_OPTIONS[0]: "menu", STAGE_OPTIONS[1]: "basic", STAGE_OPTIONS[2]: "advanced"}[selection]
    st.session_state[MODE_KEY] = mode
    if mode == "basic":
        _basic()
    elif mode == "advanced":
        _advanced()
    else:
        _menu()
