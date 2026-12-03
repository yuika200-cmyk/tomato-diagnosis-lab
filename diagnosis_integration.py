"""本体 app.py の診断処理から呼び出すための小さな橋渡し。

現在は標準の画像分類結果に対するアドバイスの差し替えを行う。
登録済みTeachable Machineモデルの画像推論そのものは変更しない。
"""
import streamlit as st
import program_improvement

CATS = {"whole": "全体", "leaf": "葉", "fruit": "実"}


def select_programs():
    """診断ボタンの前に呼ぶ。選択肢は自分が保存した改善版だけ。"""
    st.markdown("**使用するアドバイスプログラム**")
    st.caption("標準のアドバイス、または保存した自分の改善版から選べます。")
    rows = program_improvement.get_saved_programs_for_diagnosis()
    selected = {}
    for key, category in CATS.items():
        candidates = [r for r in rows
                      if r.get("category") == category
                      and r.get("model_identity") == "standard:" + category]
        by_id = {str(r["id"]): r for r in candidates}
        choice = st.selectbox(
            category + "モデルのアドバイス",
            [""] + list(by_id),
            format_func=lambda value: "標準アドバイス" if not value
                         else str(by_id[value].get("name") or "名称未設定"),
            key="diagnosis_saved_program_" + key,
        )
        if choice:
            selected[key] = by_id[choice]
    return selected


def apply_programs(predictions, selected, standard_advice_rules, normalize_label):
    """本体と同じ優先順位で最大2件返す。選択されていない種類は標準を使用。"""
    candidates = []
    for order, key in enumerate(("whole", "leaf", "fruit")):
        pred = predictions.get(key)
        if not pred:
            continue
        label = normalize_label(key, pred.get("label", ""))
        original = standard_advice_rules[key].get(label)
        if original is None and key not in selected:
            continue
        if key in selected:
            sentence = program_improvement.advice_from_saved_program(selected[key], label)
            priority = original[1] if original else 1
        else:
            sentence, priority = original
        if sentence:
            candidates.append((priority, order, sentence))
    candidates.sort(key=lambda x: (-x[0], x[1]))
    result = []
    for _, _, sentence in candidates:
        if sentence not in result:
            result.append(sentence)
        if len(result) == 2:
            break
    return " ".join(result) if result else "診断結果に対応するアドバイスが未設定です。"
