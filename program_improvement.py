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


def _setup() -> None:
    defaults = {
        "practice_editor_code_v2": STARTER_CODE,
        "practice_ai_result_v2": "葉が重なっている",
        "practice_stem_v2": "いいえ",
        "practice_dense_v2": "いいえ",
        "practice_support_v2": "いいえ",
        "practice_sun_v2": "はい",
        "practice_output_v2": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _edited() -> None:
    st.session_state.practice_output_v2 = None


def show() -> None:
    _setup()
    st.markdown('''<style>
    .program-title{font-size:clamp(25px,3vw,32px);font-weight:800;color:#193c2b;margin:4px 0 7px}
    .program-sub{font-size:14px;color:#607168;margin-bottom:13px}
    .st-key-practice_execute_v2 button{background:#2d914e!important;color:white!important;border:1px solid #2d914e!important;border-radius:9px!important}
    .st-key-practice_reset_v2 button{background:transparent!important;color:#69746d!important;border:1px solid #d5ded7!important}
    .st-key-practice_back_v2 button{background:transparent!important;color:#7b8580!important;border:0!important;box-shadow:none!important}
    </style><div class="program-title">プログラムを改善しよう</div>
    <div class="program-sub">Pythonの条件分岐を書き換えて、アドバイスの出し方を改善しましょう。</div>''', unsafe_allow_html=True)

    st.markdown("#### ① 改善前のプログラム")
    st.code(ORIGINAL_CODE, language="python")

    st.markdown("#### ② プログラムを書き換える")
    st.text_area(
        "Pythonコードを編集", key="practice_editor_code_v2",
        height=240, label_visibility="collapsed", on_change=_edited,
        help="if・elif・else と、advice に文章を入れる部分を編集できます。",
    )
    with st.expander("使える変数と書き方のヒント"):
        st.markdown("`ai_result`：AIの判定結果")
        st.markdown("`stem_fallen`：茎が倒れているか（はい／いいえ）")
        st.markdown("`leaves_dense`：葉が密集しているか（はい／いいえ）")
        st.markdown("`has_support`：支柱があるか（はい／いいえ）")
        st.markdown("`enough_sunlight`：日当たりが十分か（はい／いいえ）")
        st.markdown("条件には `==`、`!=`、`and`、`or`、`not` が使えます。")
        st.code('''if ai_result == "葉が重なっている":
    if stem_fallen == "はい":
        advice = "支柱を確認して誘引しましょう。"
    else:
        advice = "葉の重なりを観察しましょう。"''', language="python")
        st.caption("※これはヒント用の例です。編集欄のコードは自動変更されません。")

    st.markdown("#### ③ 条件を設定して試す")
    st.selectbox(
        "AIの判定（練習用）",
        ["葉が重なっている", "良好", "誘引必要"],
        key="practice_ai_result_v2", on_change=_edited,
    )
    col1, col2 = st.columns(2, gap="medium")
    with col1:
        st.radio("茎が倒れている", ["はい", "いいえ"], horizontal=True,
                 key="practice_stem_v2", on_change=_edited)
        st.radio("葉が密集している", ["はい", "いいえ"], horizontal=True,
                 key="practice_dense_v2", on_change=_edited)
    with col2:
        st.radio("支柱がある", ["はい", "いいえ"], horizontal=True,
                 key="practice_support_v2", on_change=_edited)
        st.radio("日当たりが十分", ["はい", "いいえ"], horizontal=True,
                 key="practice_sun_v2", on_change=_edited)

    if st.button("プログラムを実行する", key="practice_execute_v2", use_container_width=True):
        values = {
            "ai_result": st.session_state.practice_ai_result_v2,
            "stem_fallen": st.session_state.practice_stem_v2,
            "leaves_dense": st.session_state.practice_dense_v2,
            "has_support": st.session_state.practice_support_v2,
            "enough_sunlight": st.session_state.practice_sun_v2,
        }
        try:
            improved = run_practice(st.session_state.practice_editor_code_v2, values)
            original = run_practice(ORIGINAL_CODE, values)
            st.session_state.practice_output_v2 = {"original": original, "improved": improved}
        except PracticeCodeError as exc:
            st.session_state.practice_output_v2 = None
            st.warning(f"プログラムを確認してください：{exc}")

    if st.session_state.practice_output_v2 is not None:
        st.markdown("#### ④ 実行結果を比較する")
        left, right = st.columns(2, gap="medium")
        for panel, title, key in [(left, "改善前", "original"), (right, "改善後", "improved")]:
            with panel:
                with st.container(border=True):
                    st.markdown(f"**{title}**")
                    st.caption("表示されるアドバイス")
                    answer = st.session_state.practice_output_v2[key]
                    if answer:
                        st.write(answer)
                    else:
                        st.info("この条件ではアドバイスが表示されません。")

    st.caption("編集したコードは練習画面内だけで実行され、通常のAI診断やほかの利用者には反映されません。")
    st.button("編集内容を元に戻す", key="practice_reset_v2", on_click=_reset)
    if st.button("← 1ページ前に戻る", key="practice_back_v2"):
        st.session_state.page = "home"
        st.rerun()


def _reset() -> None:
    for key in [
        "practice_editor_code_v2", "practice_ai_result_v2", "practice_stem_v2",
        "practice_dense_v2", "practice_support_v2", "practice_sun_v2", "practice_output_v2",
    ]:
        st.session_state.pop(key, None)
