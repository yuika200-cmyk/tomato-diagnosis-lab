"""Compare original Teachable Machine classifiers and registered TFJS models.

Registered models execute in a sandboxed iframe; original local models execute
in Python. Comparison does not write diagnosis history.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from html import escape

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps

import history_cloud
from model_registry import validate_model_url

MODEL_KEYS = {"株全体": "whole", "葉": "leaf", "実": "fruit"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024


def _navigate(page):
    st.session_state.page = page
    st.session_state.force_scroll_top = True
    st.rerun()


def _get_models():
    """Get own/private and explicitly public models through user-scoped RLS.

    Database RLS is the authority; never use admin/service-role credentials here.
    """
    try:
        db = history_cloud.client()
        user = history_cloud.user()
        if db is None:
            return [], "データベースに接続できません。"
        cols = "id,name,model_type,model_url,user_id,is_public,created_at"
        if user is not None:
            # This query retrieves only the current user's private models and
            # explicitly public models, provided Supabase RLS allows them.
            rows = (db.table("model_registrations").select(cols)
                    .or_(f"user_id.eq.{user.id},is_public.eq.true")
                    .order("created_at", desc=True).execute().data or [])
        else:
            rows = (db.table("model_registrations").select(cols)
                    .eq("is_public", True)
                    .order("created_at", desc=True).execute().data or [])
    except Exception:
        return [], "一覧の読み込みに失敗しました。"

    valid = []
    for row in rows:
        if row.get("model_type") not in MODEL_KEYS:
            continue
        try:
            row["model_url"] = validate_model_url(row.get("model_url", ""))
        except (ValueError, TypeError):
            continue
        if user is None and not row.get("is_public"):
            continue
        if user is not None and str(row.get("user_id")) != str(user.id) and not row.get("is_public"):
            continue
        valid.append(row)
    return valid, None


def _prepare_image(uploaded):
    if uploaded.size > MAX_IMAGE_BYTES:
        raise ValueError("画像は10MB以下にしてください。")
    with Image.open(io.BytesIO(uploaded.getvalue())) as image:
        image.load()
        image = ImageOps.exif_transpose(image).convert("RGB")
        if image.width * image.height > 25_000_000:
            raise ValueError("画像が大きすぎます。")
        image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=85)
        return out.getvalue()


def _registered_results_iframe(model_url, image_bytes):
    """Runs only the improved TFJS model in the browser with safe text output."""
    model_js = json.dumps(validate_model_url(model_url))
    photo_js = json.dumps("data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii"))
    html = r'''<!doctype html><html lang="ja"><head><meta charset="utf-8"/>
<style>
*{box-sizing:border-box}body{font-family:system-ui,-apple-system,sans-serif;color:#173b2b;margin:0;background:#fff}
.panel{border:1px solid #d9e6dd;border-radius:12px;padding:17px;min-height:246px}
.head{font-size:14px;font-weight:800;color:#657d6c;margin-bottom:12px}
.label{font-size:12px;color:#60756a;margin:10px 0 4px}
#status{font-size:25px;font-weight:800;line-height:1.45;overflow-wrap:anywhere;margin:4px 0 12px}
.score{font-size:13px;color:#6b7d72;margin-bottom:16px}details{border-top:1px solid #e4eee6;padding-top:10px;margin-top:12px}summary{cursor:pointer;font-size:12px;color:#506c5a}
.line{display:flex;justify-content:space-between;gap:12px;font-size:12px;margin:12px 0 5px}
.bar{height:8px;background:#e8f1ea;border-radius:8px;overflow:hidden}
.fill{background:#4b9b68;height:100%;border-radius:8px}
.note{font-size:11px;color:#75847a;line-height:1.5;margin-top:14px}
</style>
<script src="https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@1.3.1/dist/tf.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@teachablemachine/image@0.8/dist/teachablemachine-image.min.js"></script>
</head><body><div class="panel"><div class="head">改善モデル</div>
<div class="label">判定結果</div><div id="status">モデルを読み込んでいます…</div>
<div id="score" class="score"></div><details><summary>各分類の予測確率を見る</summary><div id="results"></div></details></div>
<script>
const url=__URL__, photo=__PHOTO__;
function node(tag,cls,content){let x=document.createElement(tag);if(cls)x.className=cls;if(content!==undefined)x.textContent=content;return x;}
(async()=>{let s=document.getElementById('status'), box=document.getElementById('results');
try{if(!window.tmImage)throw Error('AIの読み込みライブラリを取得できません。');
let image=new Image();image.src=photo;
await new Promise((ok,bad)=>{image.onload=ok;image.onerror=()=>bad(Error('画像を読み込めません。'));});
const model=await tmImage.load(url+'model.json',url+'metadata.json');
const results=await model.predict(image,false);
if(!results.length)throw Error('分類結果がありません。');
results.sort((a,b)=>b.probability-a.probability);
s.textContent=results[0].className;
document.getElementById('score').textContent='予測確率 '+(results[0].probability*100).toFixed(1)+'%';
for(const r of results){const pct=Math.max(0,Math.min(100,r.probability*100));
const line=node('div','line');line.append(node('span','',r.className),node('strong','',pct.toFixed(1)+'%'));
const bar=node('div','bar'),fill=node('div','fill');fill.style.width=pct+'%';bar.append(fill);box.append(line,bar);}
}catch(e){s.textContent='判定できませんでした。';box.append(node('p','note','モデルURL・ネットワーク・モデル形式を確認してください。'+String(e.message||e)));}
})();
</script></body></html>'''
    html = html.replace("__URL__", model_js).replace("__PHOTO__", photo_js)
    components.html(html, height=290, scrolling=True)


def _observed_labels(model_key):
    """Read real labels of the local baseline classifier, without inventing categories."""
    names = []
    path = Path(__file__).resolve().parent / "models" / model_key / "labels.txt"
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(maxsplit=1)
            name = parts[1] if len(parts) == 2 and parts[0].isdigit() else line
            if name not in names:
                names.append(name)
    except (OSError, ValueError):
        pass
    return names


def _preview_photo(jpeg):
    """HTML photo preview avoids project-wide CSS breaking Streamlit st.image."""
    encoded = base64.b64encode(jpeg).decode("ascii")
    st.markdown(
        '<div style="max-width:390px;margin:0 auto">'
        '<img alt="比較に使うミニトマトの写真" '
        'style="width:100%;height:auto;max-height:330px;object-fit:contain;'
        'border-radius:12px;border:1px solid #d7e4db;display:block" '
        f'src="data:image/jpeg;base64,{encoded}" />'
        '</div>', unsafe_allow_html=True)

def _page_style():
    """Limit comparison screen styles to this page, without altering normal diagnosis."""
    st.markdown("""
    <style>
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker) {
      max-width: 990px !important;
      padding-top: 1.0rem !important;
    }
    .compare-page-marker {display:none}
    .compare-heading {font-size:clamp(25px,3vw,30px); font-weight:850;
      line-height:1.4;color:#173b2b;margin:0 0 6px}
    .compare-subtitle {font-size:14px;color:#687c70;margin-bottom:18px}
    .compare-step {font-size:17px;font-weight:760;color:#234b35;margin-top:5px;margin-bottom:8px}
    .compare-muted {font-size:12px;color:#738479;margin-top:4px}
    .compare-result-title {font-size:18px;font-weight:800;margin:10px 0 0;color:#234b35}
    .compare-prediction {font-size:25px;font-weight:850;line-height:1.35;color:#173b2b;margin:10px 0}
    .compare-prob {font-size:13px;color:#687c70;margin-top:10px}

    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      [data-testid="stFileUploader"] section,
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      [data-testid="stFileUploaderDropzone"] {
       min-height:135px !important; padding:15px !important;
    }
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      [data-testid="stFileUploaderDropzone"]::before {
       content:"写真を選択してください" !important;
       font-size:15px !important;
    }
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      [data-testid="stFileUploaderDropzone"]::after {content:"JPG・PNG・HEIC／最大10MB" !important}
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      div[data-testid="stButton"] button {min-height:43px !important;font-size:15px !important}
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_change_photo button {background:transparent !important;background-image:none !important;
        border:1px solid #d6e2d9 !important;box-shadow:none !important;color:#60796b !important;}
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_back button,
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_back_empty button {
        background:transparent !important;background-image:none !important;
        border:none !important;box-shadow:none !important;
        color:#7a8680 !important;font-size:13px !important;
        font-weight:500 !important;min-height:30px !important;
        padding-left:0 !important;padding-right:0 !important;
    }
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_back button:hover,
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_back_empty button:hover {
        background:transparent !important;color:#57665e !important;border:none !important;
    }
    </style>
    <style>
    /* 比較診断画面の戻るボタンを共通の灰色文字リンクにする */
    .st-key-compare_back button,
    .st-key-compare_back_empty button,
    div[data-testid="stMainBlockContainer"] .st-key-compare_back button,
    div[data-testid="stMainBlockContainer"] .st-key-compare_back_empty button {
      background: transparent !important;
      background-image: none !important;
      border: none !important;
      border-radius: 0 !important;
      box-shadow: none !important;
      color: #808b84 !important;
      font-size: 13px !important;
      font-weight: 400 !important;
      padding: 0 !important;
      min-height: 30px !important;
      width: auto !important;
    }
    .st-key-compare_back button:hover,
    .st-key-compare_back_empty button:hover {
      background: transparent !important;
      color: #56635a !important;
      box-shadow: none !important;
    }
    </style>
    <span class="compare-page-marker"></span>
    """, unsafe_allow_html=True)


def show(predict_three_models):
    _page_style()
    st.markdown('<div class="compare-heading">AIモデルの比較診断</div>', unsafe_allow_html=True)
    st.markdown('<div class="compare-subtitle">同じ写真を元のモデルと改善モデルで診断し、結果の違いを確認します。</div>', unsafe_allow_html=True)
    models, error = _get_models()
    if not models:
        # The technical fetch error is retained in `error` for diagnosis but
        # must not be shown as a second red alert on this screen.
        st.info("比較できるモデルがありません。公開モデルか、自分が登録したモデルが必要です。")
        _left, center, _right = st.columns([1, 1.35, 1])
        with center:
            if st.button("自分のモデルを登録する", key="compare_go_register", use_container_width=True):
                _navigate("model_registry")
        if st.button("← 1ページ前に戻る", key="compare_back_empty"):
            _navigate("model_improve")
        return

    labels = [f"{row['name']}（{row['model_type']}・{'公開' if row.get('is_public') else '本人のみ'}）" for row in models]
    requested_id = st.session_state.pop("compare_requested_model_id", None)
    if requested_id is not None:
        for idx, row in enumerate(models):
            if str(row.get("id")) == str(requested_id):
                st.session_state.compare_model_select = idx
                break
    if st.session_state.get("compare_model_select", 0) not in range(len(models)):
        st.session_state.compare_model_select = 0
    st.markdown('<div class="compare-step">① 比較するAIモデルを選ぶ</div>', unsafe_allow_html=True)
    selected = st.selectbox(
        "比較する改善モデル", range(len(models)), format_func=lambda i: labels[i],
        key="compare_model_select", label_visibility="collapsed",
    )
    model = models[selected]
    target = model["model_type"]
    st.caption(f"元の「{target}」モデルと、選んだ改善モデルを比較します。")
    st.divider()

    st.markdown('<div class="compare-step">② ミニトマトの写真を選ぶ</div>', unsafe_allow_html=True)
    st.session_state.setdefault("compare_photo_counter", 0)
    st.session_state.setdefault("compare_saved_jpeg", None)
    jpeg = st.session_state.compare_saved_jpeg
    if jpeg is None:
        _, center, _ = st.columns([1, 2.5, 1])
        with center:
            photo = st.file_uploader(
                "比較する写真を選択", type=["jpg", "jpeg", "png", "heic", "heif"],
                key=f"compare_photo_{st.session_state.compare_photo_counter}",
                label_visibility="collapsed",
            )
            st.caption("JPG・PNG・HEIC／最大10MB")
        if photo is not None:
            try:
                st.session_state.compare_saved_jpeg = _prepare_image(photo)
                st.session_state.pop("compare_run_token", None)
                st.rerun()
            except (ValueError, OSError) as exc:
                st.warning("写真を確認できませんでした：" + str(exc))
    else:
        _preview_photo(jpeg)
        st.markdown('<p style="text-align:center;color:#3b8960;font-size:13px;margin:8px 0 2px">✓ 写真を選択しました</p>', unsafe_allow_html=True)
        _a, center, _b = st.columns([1.25, 1.1, 1.25])
        with center:
            if st.button("写真を変更する", key="compare_change_photo", use_container_width=True):
                st.session_state.compare_saved_jpeg = None
                st.session_state.compare_photo_counter += 1
                st.session_state.pop("compare_run_token", None)
                st.rerun()

        st.divider()
        st.markdown('<div class="compare-step">③ 実際の植物の状態を選ぶ（任意）</div>', unsafe_allow_html=True)
        observed_options = ["分からない"] + _observed_labels(MODEL_KEYS[target]) + ["その他・分類に当てはまらない"]
        observed = st.selectbox(
            "写真を観察して選択", observed_options,
            key=f"compare_observed_{MODEL_KEYS[target]}", label_visibility="collapsed",
        )
        st.caption("写真を観察して考えた状態を選んでください。")

        run_key = (str(model["id"]), jpeg)
        if st.button("2つのAIで比較する", type="primary", use_container_width=True, key="compare_run"):
            st.session_state.compare_run_token = run_key
        if st.session_state.get("compare_run_token") == run_key:
            st.divider()
            st.markdown("### 比較結果")
            st.caption(f"比較項目：{target}　｜　同じ写真を2つのAIで判定")
            left, right = st.columns(2, gap="medium")
            baseline_label = None
            with left:
                with st.container(border=True):
                    st.markdown("**元のAIモデル（改善前）**")
                    st.caption("判定結果")
                    try:
                        prediction = predict_three_models(io.BytesIO(jpeg), include_fruit=(target == "実"))
                        baseline = prediction[MODEL_KEYS[target]]
                        baseline_label = str(baseline["label"])
                        pct = float(baseline["score"]) * 100
                        st.markdown(f'<div class="compare-prediction">{escape(baseline_label)}</div>', unsafe_allow_html=True)
                        st.markdown(f'<div class="compare-prob">予測確率 {pct:.1f}%</div>', unsafe_allow_html=True)
                    except Exception:
                        st.error("元のモデルで判定できませんでした。")
            with right:
                _registered_results_iframe(model["model_url"], jpeg)
            if observed == "分からない":
                st.info("写真の実際の状態と、2つの判定結果を見比べてみましょう。")
            elif observed == "その他・分類に当てはまらない":
                st.info("観察した状態は選択肢にありません。写真と2つの判定を見比べてみましょう。")
            elif baseline_label is not None:
                match = baseline_label == observed
                st.info(
                    f"観察した状態：{observed}。元のモデルの判定は観察結果と"
                    + ("一致しています。" if match else "一致していません。")
                    + " 改善モデルの判定とも比べてみましょう。"
                )
            st.caption("※予測確率は正解率ではありません。モデルの改善は、複数の未学習写真でも確認しましょう。")
            if target == "実":
                st.caption("実が写っている写真で比較してください。")
    if st.button("← 1ページ前に戻る", key="compare_back"):
        _navigate("model_improve")
