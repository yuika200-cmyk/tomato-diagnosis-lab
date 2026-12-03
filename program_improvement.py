"""AI生育診断アプリ：生徒用プログラム改善画面。

app.py から program_improvement.show() で呼び出します。
学習用の模擬実行と利用者別の改善プログラム保存に対応します。
"""

import html
import uuid
from datetime import datetime, timezone, timedelta
import ast
import json
import re
from urllib.parse import urlsplit
from urllib.request import urlopen
import streamlit as st

try:
    from streamlit_ace import st_ace
except ImportError:
    st_ace = None

GREEN = "#3D8162"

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


# 保存済み改善プログラムの管理。Supabase の RLS がユーザーごとの権限を保証します。
SAVED_TABLE = "program_improvements"


def _db_user():
    try:
        import history_cloud
        return history_cloud.client(), history_cloud.user()
    except Exception:
        return None, None


def _my_programs(category=None):
    db, user = _db_user()
    if user is None or db is None:
        return [], "保存・読込にはログインが必要です。"
    try:
        q = (db.table(SAVED_TABLE)
             .select("id,name,model_identity,model_source,category,model_registration_id,mode,code,advice_map,labels,created_at,updated_at")
             .eq("user_id", str(user.id)))
        if category is not None:
            q = q.eq("category", category)
        return q.order("updated_at", desc=True).limit(100).execute().data or [], None
    except Exception:
        return [], "改善プログラムを読み込めません。データベースの設定と接続を確認してください。"


def _save_program(record, existing_id=None):
    db, user = _db_user()
    if user is None or db is None:
        raise ValueError("保存するにはログインが必要です。")
    payload = dict(record)
    payload["user_id"] = str(user.id)
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    try:
        if existing_id:
            result = (db.table(SAVED_TABLE).update(payload).eq("id", str(existing_id))
                      .eq("user_id", str(user.id)).execute())
            rows = result.data or []
            if not rows:
                raise ValueError("更新できませんでした。自分の保存データか確認してください。")
        else:
            rows = (db.table(SAVED_TABLE).insert(payload).execute()).data or []
            if not rows:
                raise ValueError("保存できませんでした。")
        return rows[0]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("保存に失敗しました。SQL設定とログイン状態を確認してください。") from exc


def _delete_program(row_id):
    """本人の保存データ1件のみを削除。権限はSupabase RLSでも制限。"""
    db, user = _db_user()
    if db is None or user is None:
        raise ValueError("削除するにはログインが必要です。")
    try:
        result = (db.table(SAVED_TABLE).delete()
                  .eq("id", str(row_id))
                  .eq("user_id", str(user.id)).execute())
        if not result.data:
            raise ValueError("削除できませんでした。自分の保存データか確認してください。")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("削除できませんでした。接続を確認してください。") from exc


def _persist_section(mode, identity, category, labels, code, before_map, after_map):
    """ログイン中の本人専用に保存する。再編集時は選択中の保存版を更新。"""
    if not labels:
        return
    db, user = _db_user()
    if user is None or db is None:
        st.info("改善版を保存するにはログインしてください。")
        return
    loaded_id = st.session_state.get(f"pi_load_{identity}_{mode}", "")
    saved, error = _my_programs(category)
    if error:
        st.warning(error)
        return
    # 別の改善方法で再編集する場合も、元の保存レコードを更新する。
    selected = next((r for r in saved if str(r.get("id")) == str(loaded_id)
                     and r.get("model_identity") == identity), None)
    st.markdown("**改善したプログラムを保存する**")
    # 新規保存時は空欄。再編集時は保存済みの名前を引き継ぐ。
    default_name = str(selected.get("name") or "") if selected else ""
    name_key = f"pi_save_name_{mode}_{identity}_{loaded_id or 'new'}"
    name = st.text_input("プログラム名", value=default_name, max_chars=80, key=name_key)
    if st.button("💾 プログラムを保存する", type="primary", use_container_width=True,
                 key=f"pi_save_btn_{mode}_{identity}_{loaded_id or 'new'}"):
        if not name.strip():
            st.error("プログラム名を入力してください。")
            return
        model_registration_id = identity.split(":", 1)[1] if identity.startswith("registered:") else None
        record = {
            "name": name.strip(), "model_identity": identity,
            "model_source": "registered" if model_registration_id else "standard",
            "model_registration_id": model_registration_id,
            "category": category, "mode": mode,
            "code": code, "advice_map": after_map,
            "labels": list(labels),
        }
        try:
            saved_row = _save_program(record, str(selected["id"]) if selected else None)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.session_state["pi_recent_saved"] = saved_row.get("id")
            st.success("保存しました！『保存したプログラムを見る』から確認・再編集できます。")


def _load_draft(identity, mode):
    # 保存したプログラムは①/②いずれの方式でも再編集できる。
    rows, _ = _my_programs()
    return [r for r in rows if r.get("model_identity") == identity]


def _load_selector(identity, mode):
    rows = _load_draft(identity, mode)
    if not rows:
        return None
    by_id = {str(r["id"]): r for r in rows}
    current_key = f"pi_load_{identity}_{mode}"
    if str(st.session_state.get(current_key, "")) not in by_id:
        st.session_state[current_key] = ""
    choice = st.selectbox("保存した改善版を再編集", [""] + list(by_id),
        format_func=lambda key: ("新規に編集する" if not key else
                                f"{by_id[key].get('name') or '名称未設定'}"
                                f"（{'内容' if by_id[key].get('mode') == 'advice' else '仕組み'}）"),
        key=current_key)
    return by_id.get(choice)


def get_saved_programs_for_diagnosis(category=None):
    """app.py が使う公開API：ログイン中ユーザーの保存版のみ返す。"""
    return _my_programs(category)[0]


def advice_from_saved_program(row, diagnosis_label):
    """保存された設定からアドバイスを決定。任意のPythonコードは実行しない。"""
    label = str(diagnosis_label or "")
    if row.get("mode") == "advice":
        mapping = row.get("advice_map") or {}
        if not isinstance(mapping, dict):
            raise ValueError("保存内容が不正です。")
        return str(mapping.get(label, "診断結果に対応するアドバイスが未設定です。"))
    cat = row.get("category")
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}.get(cat)
    if not variable:
        raise ValueError("モデルの種類が不正です。")
    return _validate_and_run_code(str(row.get("code") or ""), variable, label)


def _styles():
    """本体の診断・記録画面に合わせた、ページ内だけのデザイン。"""
    # CSSはf-stringにしない。PythonがCSSの波かっこを解釈しないようにする。
    css = """
<style>
/* 同じアプリの他画面に影響しないよう本画面だけに限定 */
.st-key-pi_root {
    --pi-green: #3D8162;
    --pi-dark: #28463A;
    --pi-border: #DCE9E0;
    --pi-pale: #F5F9F6;
    color: #293E33;
}
.st-key-pi_root .pi-title {
    font-size: 1.50rem; font-weight: 750; color: #28463A;
    margin: .15rem 0 .65rem; line-height: 1.45;
}
.st-key-pi_root .pi-step {
    font-size: 1.02rem; font-weight: 700; color: #28463A;
    margin: .5rem 0 .3rem; line-height: 1.5;
}
.st-key-pi_root .pi-circle {
    display: inline-grid; place-items: center; width: 1.9rem; height: 1.9rem;
    background: #E9F3EC; color: #3D8162; border-radius: 10px;
    margin-right: .55rem; font-weight: 750;
}
.st-key-pi_root .pi-card-title {
    font-size: 1rem; font-weight: 750; color: #28463A;
    margin: 0 0 .5rem; line-height: 1.5;
}
.st-key-pi_root .pi-card-desc {
    font-size: .92rem; color: #586A60; min-height: 2.6rem;
    line-height: 1.6;
}
.st-key-pi_root .pi-code-head {font-size: .87rem; color: #63766B; margin-bottom: .3rem;}
.st-key-pi_root .pi-code-line {
    font-family: Consolas, 'Noto Sans Mono', monospace;
    font-size: .96rem; line-height: 1.65; white-space: pre-wrap; color: #293E33;
}
.st-key-pi_root .pi-note {font-size: .85rem; color: #68796F;}
/* タブ、選択欄、ボタンのアクセント */
.st-key-pi_root button[kind="primary"] {
    background: #3D8162 !important; border-color: #3D8162 !important;
    color: #fff !important; font-weight: 700;
}
.st-key-pi_root button[kind="primary"]:hover {
    background: #326B51 !important; border-color: #326B51 !important;
}
.st-key-pi_root button:not([kind="primary"]) {border-radius: 9px;}
.st-key-pi_root [data-testid="stRadio"] label,
.st-key-pi_root [data-testid="stSelectbox"] label,
.st-key-pi_root [data-testid="stTextInput"] label {
    color: #354C3F;
}
.st-key-pi_root [data-testid="stVerticalBlockBorderWrapper"] {
    border-color: #DCE9E0;
    border-radius: 13px;
}
/* 保存プログラム一覧：共通の緑とシンプルなカード */
.st-key-pi_root .pi-saved-name {
    color: #28463A; font-size: 1.02rem; font-weight: 750;
    line-height: 1.5; overflow-wrap: anywhere;
}
.st-key-pi_root .pi-saved-meta {
    color: #63766B; font-size: .83rem; line-height: 1.65;
    margin-top: .1rem;
}
.st-key-pi_root .pi-saved-date {
    color: #596F62; font-size: .84rem; margin-top: .15rem;
}
.st-key-pi_root div[class*="st-key-pi_saved_card_"] {
    background: #FFFFFF; border: 1px solid #DCE9E0;
    border-radius: 12px; padding: .8rem 1rem;
}
.st-key-pi_root div[class*="st-key-pi_saved_card_"] [data-testid="stVerticalBlock"] {
    gap: .35rem !important;
}
/* 改善方法選択画面：3つのカードを同じ高さに揃える */
.st-key-pi_root [class*="st-key-pi_menu_"] [data-testid="stVerticalBlock"] {
    gap: .6rem !important;
}
.st-key-pi_root [class*="st-key-pi_menu_"] [data-testid="stVerticalBlockBorderWrapper"] {
    background: #fff !important;
    border: 1px solid #DFE8E1 !important;
}
.st-key-pi_root [class*="st-key-pi_menu_"] .pi-card-title {
    font-size: clamp(.9rem, 1.1vw, 1.03rem) !important;
    line-height: 1.45 !important;
}
.st-key-pi_root [class*="st-key-pi_menu_"] .pi-card-desc {
    font-size: .83rem !important;
    line-height: 1.55 !important;
    min-height: 3.6em;
}
.st-key-pi_root [class*="st-key-pi_menu_"] button[kind="primary"] {
    font-size: .86rem !important;
    white-space: normal !important;
    min-height: 2.9rem !important;
    background: #3D8162 !important;
    border-color: #3D8162 !important;
    color: white !important;
}
.st-key-pi_open_diagnose_saved button {
    background: #3D8162 !important;
    border-color: #3D8162 !important;
    color: #fff !important;
    font-size: 1rem !important;
    font-weight: 750 !important;
    min-height: 3.05rem !important;
}
@media (max-width: 750px) {
    .st-key-pi_root [class*="st-key-pi_menu_"] .pi-card-desc {min-height: 0;}
}
/* ① コードと穴埋め欄 */
.st-key-pi_code_editor {
    background: #F5F9F6; border: 1px solid #DCE9E0;
    border-radius: 12px; padding: .9rem .85rem;
}
.st-key-pi_code_editor [data-testid="stTextInput"] input {
    font-family: Consolas, 'Noto Sans Mono', monospace;
    font-size: .96rem; min-height: 2.3rem; padding: .32rem .55rem;
    border: 1px solid #AACBBB; border-radius: 7px;
    background: #fff; color: #293E33;
}
.st-key-pi_code_editor [data-testid="stVerticalBlock"] {gap: .3rem;}
/* ② 編集欄：周囲の画面と同じ柔らかい緑、読みやすい文字 */
.st-key-pi_root div[class*="st-key-pi_free_code_"] textarea {
    font-family: Consolas, 'Noto Sans Mono CJK JP', 'Courier New', monospace !important;
    font-size: 17px !important; line-height: 1.75 !important;
    color: #293E33 !important; background: #FBFDFC !important;
    border: 1.5px solid #AACBBB !important; border-radius: 10px !important;
    tab-size: 4;
}
.st-key-pi_root div[class*="st-key-pi_free_code_"] textarea:focus {
    border-color: #3D8162 !important;
    box-shadow: 0 0 0 1px #3D8162 !important;
}
/* 色分けしたPythonコードの枠 */
.st-key-pi_color_preview [data-testid="stCodeBlock"] {
    border: 1px solid #DCE9E0; border-radius: 10px; overflow: hidden;
}
.st-key-pi_color_preview pre, .st-key-pi_color_preview code {
    font-size: 16px !important; line-height: 1.7 !important;
}
/* エディタ周りを他のカードと統一（Ace自体はiframeのため外枠に適用） */
.st-key-pi_ace_card {
    background: #FFFFFF !important;
    border: 1px solid #DFE8E1 !important;
    border-radius: 12px !important;
    padding: .72rem .85rem .8rem !important;
    box-shadow: none !important;
}
.st-key-pi_ace_card [data-testid="stVerticalBlock"] {
    gap: .32rem !important;
}
.st-key-pi_ace_card iframe {
    display: block !important;
    width: 100% !important;
    border: 1px solid #E3EBE5 !important;
    border-radius: 7px !important;
    background: #FFFFFF !important;
    box-shadow: none !important;
}
.st-key-pi_ace_card button[kind="secondary"] {
    background: #FFFFFF !important;
    color: #3D8162 !important;
    border: 1px solid #C5D7CA !important;
}
/* 復元ボタンは控えめな小さい操作にする */
.st-key-pi_root [class*="st-key-pi_reset_condition_"] button {
    min-height: 2.1rem !important;
    padding: .25rem .5rem !important;
    font-size: .78rem !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
    box-shadow: none !important;
}
/* 戻る操作は各編集画面に一つだけ、既存の戻るボタンと同じ淡い色 */
.st-key-pi_back button {
    background: transparent !important;
    color: #60766B !important;
    border: 1px solid #DCE9E0 !important;
    font-size: .9rem !important;
    font-weight: 500 !important;
    box-shadow: none !important;
}
/* ② Ace編集画面：余白・フォント・枠色を他ページと統一 */
.st-key-pi_root .ace_editor {
    border: 1px solid #B9D4C3 !important;
    border-radius: 12px !important;
    font-family: Consolas, 'Noto Sans Mono CJK JP', 'Yu Gothic', monospace !important;
    line-height: 1.65 !important;
}
.st-key-pi_root .ace_gutter {
    background: #F0F6F1 !important;
    color: #66786C !important;
}
.st-key-pi_root .ace_gutter-active-line {background: #E4F1E7 !important;}
.st-key-pi_root .ace_marker-layer .ace_active-line {background: #F3F9F4 !important;}
.st-key-pi_root .ace_string {color: #28764B !important;}
.st-key-pi_root .ace_keyword {color: #9751A1 !important;}
.st-key-pi_root .ace_support.ace_function {color: #356DB0 !important;}
.st-key-pi_root .ace_cursor {color: #3D8162 !important;}
.st-key-pi_root button[kind="secondary"] {
    background: #fff !important; color: #2B6B4E !important;
    border: 1px solid #AFCDB9 !important; font-weight: 650 !important;
}
.st-key-pi_root button[kind="secondary"]:hover {
    background: #F0F8F2 !important; border-color: #3D8162 !important;
}
/* テンプレート復元ボタンは主操作より目立ちすぎない白背景 */
.st-key-pi_root button[kind="secondary"] {
    border-color: #C7D9CC; color: #3D8162;
}
</style>
"""
    st.markdown(css, unsafe_allow_html=True)


def _nav(page):
    st.session_state["pi_page"] = page


def _return_to_choice():
    """編集・保存一覧の末尾に一度だけ表示する戻る操作。"""
    st.write("")
    with st.container(key="pi_back"):
        if st.button("← 改善方法を選ぶ画面に戻る", key="pi_return_to_choice",
                     type="secondary", use_container_width=True):
            st.session_state["pi_page"] = "choose"
            st.session_state.pop("pi_comparison", None)
            st.session_state.pop("pi_condition_comparison", None)
            st.rerun()


def _choose():
    st.markdown('<div class="pi-title">プログラムを改善しよう</div>', unsafe_allow_html=True)
    first, second, third = st.columns(3, gap="small")
    with first:
        with st.container(border=True, key="pi_menu_advice_card"):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">①</span>アドバイスの内容を改善する</div>', unsafe_allow_html=True)
            st.markdown('<div class="pi-card-desc">アドバイスの文章を、より具体的で分かりやすくします。</div>', unsafe_allow_html=True)
            if st.button("① 内容を改善する  ›", type="primary", use_container_width=True, key="pi_open_advice"):
                _nav("advice")
                st.rerun()
    with second:
        with st.container(border=True, key="pi_menu_conditions_card"):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">②</span>アドバイスの仕組みを改善する</div>', unsafe_allow_html=True)
            st.markdown('<div class="pi-card-desc">栽培状況に合わせて、異なるアドバイスを表示します。</div>', unsafe_allow_html=True)
            if st.button("② 仕組みを改善する  ›", type="primary", use_container_width=True, key="pi_open_condition"):
                _nav("conditions")
                st.rerun()
    with third:
        with st.container(border=True, key="pi_menu_saved_card"):
            st.markdown('<div class="pi-card-title"><span class="pi-circle">③</span>保存したプログラム</div>', unsafe_allow_html=True)
            st.markdown('<div class="pi-card-desc">保存した内容を確認・再編集・削除できます。</div>', unsafe_allow_html=True)
            if st.button("③ 保存したプログラムを見る  ›", type="primary", use_container_width=True, key="pi_open_saved"):
                _nav("saved")
                st.rerun()

    st.write("")
    if st.button("🌱 保存したプログラムで診断する", type="primary", key="pi_open_diagnose_saved",
                 use_container_width=True):
        _nav("diagnose_saved")
        st.rerun()


def _show_diagnose_saved():
    """Select one of the user's saved standard-model programs for a real diagnosis."""
    st.markdown('<div class="pi-title">保存したプログラムで診断する</div>', unsafe_allow_html=True)
    st.caption("使用するプログラムを選んで、ミニトマトの写真を診断しましょう。")
    rows, error = _my_programs()
    if error:
        st.warning(error)
        return
    eligible = [r for r in rows if r.get("id") and r.get("model_source") == "standard"
                and r.get("category") in ("全体", "葉", "実")
                and r.get("model_identity") == "standard:" + str(r.get("category"))]
    eligible.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    if not eligible:
        st.info("診断に使用できる保存済みプログラムはまだありません。標準モデルのプログラムを改善して保存してください。")
        return
    options = {str(r["id"]): r for r in eligible}
    choice = st.selectbox(
        "診断で使用するプログラム",
        list(options),
        format_func=lambda k: str(options[k].get("name") or "名称未設定") + "（" +
            str(options[k].get("category")) + "／" +
            _format_saved_datetime(options[k].get("created_at")) + "）",
        key="pi_diagnosis_saved_choice",
    )
    row = options[choice]
    with st.container(border=True):
        st.markdown("**" + html.escape(str(row.get("name") or "名称未設定")) + "**")
        st.caption(str(row.get("category")) + "モデル ／ 保存日時：" +
                   _format_saved_datetime(row.get("created_at")))
    if st.button("このプログラムを使って診断する", type="primary",
                 use_container_width=True, key="pi_start_saved_diagnosis"):
        # The diagnosis page checks current-user ownership in the database again.
        st.session_state["diagnosis_program_id"] = choice
        st.session_state["page"] = "diagnosis_upload"
        st.session_state["force_scroll_top"] = True
        st.rerun()
    st.caption("現在は標準AIモデル用の保存プログラムに対応しています。登録した改善AIモデルそのものを使う診断は未対応です。")


def _format_saved_datetime(value):
    """Supabase の ISO 日時を日本時間で表示する。"""
    if not value:
        return "日時不明"
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone(timedelta(hours=9))).strftime("%Y/%m/%d %H:%M")
    except (ValueError, TypeError, OverflowError):
        return "日時不明"


def _show_saved():
    """本人が保存した改善版を、保存日時の新しい順で表示する。"""
    st.markdown('<div class="pi-title">保存したプログラム一覧</div>', unsafe_allow_html=True)
    st.caption("プログラム名を選ぶと、内容の確認・再編集ができます。")
    rows, error = _my_programs()
    if error:
        st.warning(error)
        return
    rows = [row for row in rows if row.get("id")]
    if not rows:
        st.info("保存済みのプログラムはありません。改善したプログラムを保存すると、ここに表示されます。")
        return

    # created_at は新規保存時の日時。updated_at による並べ替えはしない。
    def date_key(row):
        try:
            return datetime.fromisoformat(str(row.get("created_at") or "").replace("Z", "+00:00")).timestamp()
        except (ValueError, TypeError, OverflowError):
            return 0
    rows.sort(key=date_key, reverse=True)
    st.caption(f"{len(rows)}件の保存データ ／ 新しく保存した順")
    expanded_id = str(st.session_state.get("pi_saved_expanded_id") or "")

    for row in rows:
        row_id = str(row["id"])
        saved_name = html.escape(str(row.get("name") or "名称未設定"))
        source = "改善モデル" if row.get("model_source") == "registered" else "標準モデル"
        category = str(row.get("category") or "種類未設定")
        category_text = html.escape(category)
        mode = "① アドバイスの内容" if row.get("mode") == "advice" else "② アドバイスの仕組み"
        saved_at = _format_saved_datetime(row.get("created_at"))
        updated_at = _format_saved_datetime(row.get("updated_at"))
        with st.container(border=True, key=f"pi_saved_card_{row_id}"):
            st.markdown(
                f'<div style="font-size:19px;font-weight:800;line-height:1.5;color:#244b39;overflow-wrap:anywhere">'
                f'{saved_name}</div>', unsafe_allow_html=True,
            )
            st.markdown(
                f'<div style="font-size:13px;color:#526b5a;line-height:1.7">'
                f'{source} ／ {category_text} ／ {mode}</div>'
                f'<div style="font-size:14px;color:#3d8162;font-weight:650;margin-top:3px">'
                f'保存日時：{saved_at}</div>', unsafe_allow_html=True,
            )
            if updated_at != saved_at and updated_at != "日時不明":
                st.caption(f"最終更新：{updated_at}")

            is_open = expanded_id == row_id
            if st.button("内容を閉じる" if is_open else "内容を見る", key=f"pi_saved_detail_{row_id}",
                         type="secondary", use_container_width=False):
                st.session_state["pi_saved_expanded_id"] = "" if is_open else row_id
                st.rerun()
            if not is_open:
                continue
            st.markdown("**保存したPythonプログラム**")
            st.code(str(row.get("code") or "# 保存したコードはありません"), language="python")
            mapping = row.get("advice_map") or {}
            if isinstance(mapping, dict) and mapping:
                with st.expander("分類ごとのアドバイスを見る"):
                    for label, advice in mapping.items():
                        st.markdown(f"**{html.escape(str(label))}**")
                        st.write(str(advice))
            edit_mode_label = st.radio(
                "再編集する方法を選ぼう",
                ["① アドバイスの内容を改善する", "② アドバイスの仕組みを改善する"],
                index=0 if row.get("mode") == "advice" else 1,
                horizontal=True,
                key=f"pi_saved_edit_mode_{row_id}",
            )
            if st.button("選んだ方法で再編集する", type="primary", use_container_width=True,
                         key=f"pi_edit_saved_{row_id}"):
                edit_mode = ("advice" if edit_mode_label.startswith("①") else "conditions")
                edit_category = str(row.get("category"))
                identity = str(row.get("model_identity"))
                if edit_category not in ("全体", "葉", "実"):
                    st.error("保存情報が不正なため再編集できません。")
                    return
                if not (identity == f"standard:{edit_category}" or identity.startswith("registered:")):
                    st.error("モデルの登録情報が一致しません。")
                    return
                is_registered = identity.startswith("registered:")
                # 編集先のラジオとモデル選択を設定してからページを切り替える。
                prefix = "pi_advice" if edit_mode == "advice" else "pi_condition"
                st.session_state[f"{prefix}_source"] = "改善したモデル" if is_registered else "標準モデル"
                st.session_state[f"{prefix}_category"] = edit_category
                if is_registered:
                    model_id = identity.split(":", 1)[1]
                    st.session_state["pi_registered_model_id" if edit_mode == "advice" else "pi_cond_registered_id"] = model_id
                st.session_state[f"pi_load_{identity}_{edit_mode}"] = row_id
                _nav(edit_mode)
                st.rerun()

            st.divider()
            if row.get("model_source") == "standard" and row.get("model_identity") == f"standard:{category}":
                if st.button("🌱 このプログラムを使って診断する", type="primary",
                             use_container_width=True, key=f"pi_diagnose_saved_{row_id}"):
                    # ID だけ保持し、診断時にログイン済みの本人の DB から再取得する。
                    st.session_state["diagnosis_program_id"] = row_id
                    st.session_state["page"] = "diagnosis_upload"
                    st.session_state["force_scroll_top"] = True
                    st.rerun()
            else:
                st.caption("このプログラムは登録済みAIモデル用です。モデル自体を使う診断への接続は今後対応します。")

            with st.expander("このプログラムを削除する", expanded=False):
                st.warning("削除したプログラムは元に戻せません。")
                with st.form(key=f"pi_delete_form_{row_id}"):
                    confirmed = st.checkbox("このプログラムを削除することを確認しました")
                    submitted = st.form_submit_button("削除を確定する")
                if submitted:
                    if not confirmed:
                        st.warning("確認欄にチェックを入れてください。")
                    else:
                        try:
                            _delete_program(row_id)
                        except ValueError as exc:
                            st.error(str(exc))
                        else:
                            st.session_state["pi_saved_expanded_id"] = ""
                            for key in list(st.session_state.keys()):
                                if key.startswith("pi_load_") and str(st.session_state[key]) == row_id:
                                    st.session_state[key] = ""
                            st.toast("プログラムを削除しました。")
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


# 登録モデルとその分類名は実データから取得する（推測しない）。
_MODEL_ID = re.compile(r"/models/([A-Za-z0-9_-]+)/?")


def _registered_models(category):
    """現在のログイン利用者の登録モデルのみ取得。DBのRLSにも従う。"""
    try:
        import history_cloud
        db = history_cloud.client()
        user = history_cloud.user()
        if db is None:
            return [], "モデル登録のデータベースに接続できません。"
        if user is None:
            return [], "改善したモデルを選ぶにはログインしてください。"
        db_category = "株全体" if category == "全体" else category
        rows = (db.table("model_registrations")
                .select("id,name,model_type,model_url,created_at")
                .eq("user_id", str(user.id))
                .eq("model_type", db_category)
                .order("created_at", desc=True).execute().data or [])
        return rows, None
    except Exception:
        return [], "登録済みモデルを取得できませんでした。接続状態を確認してください。"


@st.cache_data(ttl=600, show_spinner=False)
def _registered_labels(model_url):
    """TMのmetadata.jsonに定義された実際の分類名を読み取る。"""
    parsed = urlsplit(str(model_url or "").strip())
    if (parsed.scheme != "https" or parsed.hostname != "teachablemachine.withgoogle.com"
            or parsed.username or parsed.password or parsed.port or parsed.query or parsed.fragment):
        raise ValueError("登録されたモデルURLが正しくありません。")
    match = _MODEL_ID.fullmatch(parsed.path)
    if not match:
        raise ValueError("登録されたモデルURLが正しくありません。")
    metadata_url = f"https://teachablemachine.withgoogle.com/models/{match.group(1)}/metadata.json"
    try:
        with urlopen(metadata_url, timeout=8) as response:
            data = response.read(128 * 1024 + 1)
        if len(data) > 128 * 1024:
            raise ValueError("分類データが大きすぎます。")
        metadata = json.loads(data.decode("utf-8"))
        raw_labels = metadata.get("labels", [])
        if not isinstance(raw_labels, list):
            raise ValueError("モデルの分類名を読み取れませんでした。")
        labels = [str(x).strip() for x in raw_labels if isinstance(x, str) and str(x).strip()]
        if not labels or len(labels) > 60 or len(set(labels)) != len(labels):
            raise ValueError("分類名を確認できませんでした。")
        return labels
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Teachable Machineから分類名を取得できませんでした。モデルの公開状態やURLをご確認ください。") from exc


def _select_advice_model():
    st.markdown('<div class="pi-step"><span class="pi-circle">1</span>改善するモデルを選ぼう</div>', unsafe_allow_html=True)
    source = st.radio("使用するモデル", ["標準モデル", "改善したモデル"], horizontal=True,
                      key="pi_advice_source")
    category = st.radio("モデルの種類", ["全体", "葉", "実"], horizontal=True,
                        key="pi_advice_category")
    if source == "標準モデル":
        return ("standard:" + category, category, list(ADVICE[category]), ADVICE[category])

    models, error = _registered_models(category)
    if error:
        st.warning(error)
        return None
    if not models:
        st.info(f"登録済みの{category}モデルがありません。「AIモデルを登録する」で登録すると選べます。")
        return None
    by_id = {str(m["id"]): m for m in models}
    model_id = st.selectbox("登録済みの改善モデル", list(by_id),
                            format_func=lambda mid: str(by_id[mid].get("name") or "名称未設定"),
                            key="pi_registered_model_id")
    if not model_id:
        return None
    selected = by_id[model_id]
    try:
        labels = _registered_labels(selected.get("model_url"))
    except ValueError as exc:
        st.error(str(exc))
        return None
    st.caption(f"選択中：{selected.get('name', '')} ／ 分類 {len(labels)}件（登録モデルから取得）")
    defaults = {name: ADVICE[category].get(name, "この診断結果に合うアドバイスを入力してください。") for name in labels}
    return ("registered:" + model_id, category, labels, defaults)


def _show_advice():
    st.markdown('<div class="pi-title">アドバイスの内容を改善する</div>', unsafe_allow_html=True)
    selected = _select_advice_model()
    if selected is None:
        return
    identity, category, labels, defaults = selected
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}[category]
    loaded = _load_selector(identity, "advice")
    st.markdown('<div class="pi-step"><span class="pi-circle">2</span>プログラムを書き換えよう</div>', unsafe_allow_html=True)
    st.caption("選んだモデルの分類をすべて表示します。緑の枠内の文章だけ変更できます。")
    # 登録モデルIDをキーに含め、異なるモデル間で変更内容が混ざるのを防ぐ。
    edits = {}
    with st.container(key="pi_code_editor"):
        st.markdown('<div class="pi-code-head">Python ｜ 条件分岐（学習用）</div>', unsafe_allow_html=True)
        for i, label in enumerate(labels):
            prefix = "if" if i == 0 else "elif"
            _line(f'{prefix} {variable} == {label!r}:')
            a, b = st.columns([1.3, 5.3], vertical_alignment="center", gap="small")
            with a:
                _line('    advice = "')
            with b:
                existing_map = loaded.get("advice_map") or {} if loaded else {}
                initial = existing_map.get(label, defaults[label])
                edits[label] = st.text_input(
                    f"{label} のアドバイス", value=initial, label_visibility="collapsed",
                    key=f"pi_edit_v3_{identity}_{loaded.get('id') if loaded else 'new'}_{i}",
                )
        _line('else:')
        _line('    advice = "診断結果に対応するアドバイスが未設定です。"')
        _line('print(advice)')

    with st.expander("書き換え後のPythonプログラム全体を見る"):
        st.code(_format_code(variable, labels, edits), language="python")
    st.caption("※ 条件分岐は教材用の表現です。モデル自体の学習内容は変更されません。")

    st.markdown('<div class="pi-step"><span class="pi-circle">3</span>実行して比較しよう</div>', unsafe_allow_html=True)
    test_label = st.selectbox("試す診断結果", labels, key=f"pi_test_label_v2_{identity}")
    if st.button("▶ プログラムを実行する", type="primary", use_container_width=True,
                 key="pi_execute_advice"):
        if not all(value.strip() for value in edits.values()):
            st.error("空欄のアドバイスがあります。文章を入力してください。")
        else:
            st.session_state["pi_comparison"] = (identity, test_label, defaults[test_label], edits[test_label], dict(edits))
    result = st.session_state.get("pi_comparison")
    if result and result[:2] == (identity, test_label) and len(result) == 5 and result[4] == edits:
        _, _, before, after, _ = result
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**変更前**")
                st.write(before)
        with right:
            with st.container(border=True):
                st.markdown("**変更後**")
                st.write(after)
        st.caption("変更内容を保存すると、本人の診断で使用する改善版として選べます。")
        _persist_section("advice", identity, category, labels,
                         _format_code(variable, labels, edits), defaults, edits)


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
    st.markdown('<div class="pi-title">アドバイスの仕組みを改善する</div>', unsafe_allow_html=True)
    st.markdown('<div class="pi-step"><span class="pi-circle">1</span>改善するモデルを選ぼう</div>', unsafe_allow_html=True)
    source = st.radio("使用するモデル", ["標準モデル", "改善したモデル"],
                      horizontal=True, key="pi_condition_source")
    model = st.radio("モデルの種類", ["全体", "葉", "実"],
                     horizontal=True, key="pi_condition_category")
    identity = "standard:" + model
    defaults = ADVICE[model]
    if source == "改善したモデル":
        models, error = _registered_models(model)
        if error:
            st.warning(error)
            return
        if not models:
            st.info("この種類の登録モデルがありません。先にモデルを登録してください。")
            return
        by_id = {str(item["id"]): item for item in models}
        selected_id = st.selectbox("登録済みの改善モデル", list(by_id),
            format_func=lambda mid: str(by_id[mid].get("name") or "名称未設定"),
            key="pi_cond_registered_id")
        if not selected_id:
            return
        try:
            labels = _registered_labels(by_id[selected_id].get("model_url"))
        except ValueError as exc:
            st.error(str(exc))
            return
        identity = "registered:" + selected_id
        defaults = {label: ADVICE[model].get(label, "栽培状況を確認しましょう。") for label in labels}
    else:
        labels = list(ADVICE[model])
    variable = {"全体": "whole_result", "葉": "leaf_result", "実": "fruit_result"}[model]
    st.markdown('<div class="pi-step"><span class="pi-circle">2</span>プログラムを書き換えよう</div>', unsafe_allow_html=True)
    st.caption("条件とアドバイスを編集できます。")
    # モデルごとの編集内容を別々に保持。再描画・切替時も途中の内容を維持する。
    loaded = _load_selector(identity, "conditions")
    editor_key = f"pi_free_code_{identity}_{loaded.get('id') if loaded else 'new'}"
    epoch_key = f"pi_ace_epoch_{identity}_{loaded.get('id') if loaded else 'new'}"
    initial_code = (str(loaded.get("code") or "") if loaded else _format_code(variable, labels, defaults))
    st.session_state.setdefault(editor_key, initial_code)
    st.session_state.setdefault(epoch_key, 0)

    # コードの長さに合わせて高さを調整し、巨大な空白を作らない。
    # タイトル・復元ボタン・エディタを一つの枠に収める。
    with st.container(border=True, key="pi_ace_card"):
        title_col, reset_col = st.columns([6.4, 1.5], vertical_alignment="center")
        with title_col:
            st.markdown("**Pythonコードを編集**")
        with reset_col:
            if st.button("↺ 初期状態に戻す", use_container_width=False,
                         key=f"pi_reset_condition_{identity}_{loaded.get('id') if loaded else 'new'}"):
                st.session_state[editor_key] = initial_code
                st.session_state[epoch_key] += 1
                st.session_state.pop("pi_condition_comparison", None)
                st.rerun()

        if st_ace is not None:
            # 初期9行程度のコードなら11行分だけ表示し、追記に応じて伸びる。
            code = st_ace(
                value=st.session_state[editor_key],
                language="python",
                theme="chrome",
                font_size=17,
                tab_size=4,
                show_gutter=True,
                show_print_margin=False,
                wrap=True,
                auto_update=True,
                min_lines=11,
                max_lines=18,
                key=f"pi_ace_{identity}_{loaded.get('id') if loaded else 'new'}_{st.session_state[epoch_key]}",
            )
            if code is None:
                code = st.session_state[editor_key]
            else:
                st.session_state[editor_key] = code
        else:
            st.warning("色分け付きエディタを利用するには requirements.txt に streamlit-ace>=0.1.1 を追加してください。")
            code = st.text_area(
                "Pythonコード", value=st.session_state[editor_key],
                height=275, key=f"pi_fallback_{identity}_{loaded.get('id') if loaded else 'new'}_{st.session_state[epoch_key]}",
                label_visibility="collapsed",
            )
            st.session_state[editor_key] = code

    # ②は比較画面を出さず、編集したプログラムを直接保存できるようにする。
    # コードは実行せず、許可したPython構文だけを検証して分類別アドバイスを求める。
    try:
        if not code.strip():
            raise ValueError("プログラムを入力してください。")
        after_map = {
            label: _validate_and_run_code(code, variable, label)
            for label in labels
        }
    except ValueError as exc:
        st.warning(f"保存する前にプログラムを確認してください：{exc}")
    else:
        _persist_section("conditions", identity, model, labels, code, defaults, after_map)


def show():
    """app.py から program_improvement.show() を呼び出す入口。"""
    _styles()
    with st.container(key="pi_root"):
        page = st.session_state.get("pi_page", "choose")
        if page == "advice":
            _show_advice()
        elif page == "conditions":
            _show_conditions()
        elif page == "saved":
            _show_saved()
        elif page == "diagnose_saved":
            _show_diagnose_saved()
        else:
            _choose()
        if page in ("advice", "conditions", "saved", "diagnose_saved"):
            _return_to_choice()


if __name__ == "__main__":
    st.set_page_config(page_title="プログラムを改善しよう | AI生育診断アプリ", page_icon="🌱", layout="centered")
    show()
