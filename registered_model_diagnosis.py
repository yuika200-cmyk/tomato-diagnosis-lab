"""Compare original Teachable Machine classifiers and registered TFJS models.

Registered models execute in a sandboxed iframe; original local models execute
in Python. Comparison does not write diagnosis history.
"""
from __future__ import annotations

import base64
import io
import json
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
        return [], "モデル一覧を取得できません。Supabaseの公開設定・通信状況を確認してください。"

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
    """TM.js executes client-side; user-supplied labels are output via textContent."""
    model_js = json.dumps(validate_model_url(model_url))
    image_js = json.dumps("data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii"))
    html = r'''<!doctype html><html lang="ja"><head><meta charset="utf-8"/>
<style>
body{font-family:system-ui,-apple-system,sans-serif;color:#173b2b;margin:0;background:#fff}
.panel{border:1px solid #d9e6dd;border-radius:12px;padding:18px;min-height:280px}
.title{font-size:16px;font-weight:800;margin:0 0 12px}
#status{font-size:16px;font-weight:750;line-height:1.5;margin:12px 0}
.line{display:flex;justify-content:space-between;gap:12px;font-size:13px;margin:10px 0 4px}
.bar{height:10px;background:#e8f1ea;border-radius:8px;overflow:hidden}
.fill{background:#2f8f47;height:100%;border-radius:8px}
.note{font-size:12px;color:#6f7f73;line-height:1.5}
</style>
<script src="https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@1.3.1/dist/tf.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@teachablemachine/image@0.8/dist/teachablemachine-image.min.js"></script>
</head><body><div class="panel"><div class="title">改善モデル</div>
<div id="status">モデルを読み込んでいます…</div><div id="results"></div>
<p class="note">表示される確率は、正解率や改善効果を保証するものではありません。</p></div>
<script>
const url=__URL__, photo=__PHOTO__;
function node(tag,cls,content){let x=document.createElement(tag);if(cls)x.className=cls;if(content!==undefined)x.textContent=content;return x;}
(async()=>{
 const s=document.getElementById('status'), box=document.getElementById('results');
 try{
  if(!window.tmImage)throw Error('AIの読み込みライブラリを取得できません。');
  const image=new Image();image.src=photo;
  await new Promise((ok,bad)=>{image.onload=ok;image.onerror=()=>bad(Error('画像を読み込めません。'));});
  const model=await tmImage.load(url+'model.json',url+'metadata.json');
  const results=await model.predict(image,false);
  if(!results.length)throw Error('分類結果がありません。');
  results.sort((a,b)=>b.probability-a.probability);
  s.textContent='判定：'+results[0].className;
  for(const r of results){const pct=Math.max(0,Math.min(100,r.probability*100));
   const line=node('div','line');line.append(node('span','',r.className),node('strong','',pct.toFixed(1)+'%'));
   const bar=node('div','bar'),fill=node('div','fill');fill.style.width=pct+'%';bar.append(fill);box.append(line,bar);
  }
 }catch(e){s.textContent='判定できませんでした。';box.append(node('p','note','公開モデルURLと通信環境を確認してください。'+String(e.message||e)));}
})();
</script></body></html>'''
    html = html.replace("__URL__", model_js).replace("__PHOTO__", image_js)
    components.html(html, height=380, scrolling=True)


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
      .st-key-compare_change_photo button,
    div[data-testid="stMainBlockContainer"]:has(.compare-page-marker)
      .st-key-compare_back button {background:transparent !important;background-image:none !important;
        border:1px solid #d6e2d9 !important;box-shadow:none !important;color:#60796b !important;}
    </style>
    <span class="compare-page-marker"></span>
    """, unsafe_allow_html=True)


def show(predict_three_models):
    _page_style()
    st.markdown('<div class="compare-heading">AIモデルの比較診断</div>', unsafe_allow_html=True)
    st.markdown('<div class="compare-subtitle">同じ写真を元のモデルと改善モデルで診断し、結果の違いを確認します。</div>', unsafe_allow_html=True)
    models, error = _get_models()
    if error:
        st.error(error)
    if not models:
        st.info("比較できる登録モデルがありません。公開モデルか、自分が登録したモデルが必要です。")
        if st.button("モデルを登録・管理する", key="compare_go_register"):
            _navigate("model_registry")
        if st.button("← AIモデルの改善へ戻る", key="compare_back_empty"):
            _navigate("model_improve")
        return

    labels = []
    for row in models:
        visibility = "公開" if row.get("is_public") else "本人のみ"
        labels.append(f"{row['name']}（{row['model_type']}・{visibility}）")
    requested_id = st.session_state.pop("compare_requested_model_id", None)
    if requested_id is not None:
        for idx, row in enumerate(models):
            if str(row.get("id")) == str(requested_id):
                st.session_state.compare_model_select = idx
                break
    selected = st.selectbox("比較する改善モデル", range(len(models)), format_func=lambda i: labels[i], key="compare_model_select")
    model = models[selected]
    target = model["model_type"]

    st.markdown("**比較するミニトマトの写真**")
    # Keep a validated compressed photo in session state. Once uploaded,
    # replace the large uploader with a clean photo preview.
    if "compare_photo_counter" not in st.session_state:
        st.session_state.compare_photo_counter = 0
    if "compare_saved_jpeg" not in st.session_state:
        st.session_state.compare_saved_jpeg = None

    jpeg = st.session_state.compare_saved_jpeg
    if jpeg is None:
        photo = st.file_uploader(
            "比較する写真を選択", type=["jpg", "jpeg", "png", "heic", "heif"],
            key=f"compare_photo_{st.session_state.compare_photo_counter}",
            label_visibility="collapsed",
        )
        st.caption("学習に使用していない写真で比較しましょう。JPG・PNG・HEIC／最大10MB")
        if photo is not None:
            try:
                st.session_state.compare_saved_jpeg = _prepare_image(photo)
                st.session_state.pop("compare_run_token", None)
                st.rerun()
            except (ValueError, OSError) as exc:
                st.warning("写真を確認できませんでした：" + str(exc))
    else:
        pic, controls = st.columns([1, 2], gap="medium")
        with pic:
            # PIL object, rather than raw JPEG bytes, for reliable Streamlit rendering.
            with Image.open(io.BytesIO(jpeg)) as image:
                st.image(image.copy(), caption="比較に使用する写真", use_container_width=True)
        with controls:
            st.success("写真を選択しました。")
            st.caption("選択した写真を2つのモデルで比較します。")
            if st.button("写真を変更する", key="compare_change_photo"):
                st.session_state.compare_saved_jpeg = None
                st.session_state.compare_photo_counter += 1
                st.session_state.pop("compare_run_token", None)
                st.rerun()

        if st.button("2つのモデルで比較する", type="primary", use_container_width=True, key="compare_run"):
            st.session_state["compare_run_token"] = (str(model["id"]), jpeg)
        if st.session_state.get("compare_run_token") == (str(model["id"]), jpeg):
            st.markdown("### 比較結果")
            left, right = st.columns(2, gap="medium")
            with left:
                with st.container(border=True):
                    st.markdown("**元のモデル**")
                    try:
                        original = predict_three_models(io.BytesIO(jpeg), include_fruit=True)
                        base = original[MODEL_KEYS[target]]
                        st.markdown("**判定：** " + escape(str(base["label"])))
                        st.caption(f"判定確率：{base['score']*100:.1f}%")
                        st.progress(max(0.0, min(1.0, base["score"])))
                    except Exception:
                        st.error("元のモデルを読み込めませんでした。モデルファイルを確認してください。")
            with right:
                _registered_results_iframe(model["model_url"], jpeg)
            st.info("判定が変化しただけでは精度向上とは言えません。実際の状態と照合し、複数の未学習画像で評価しましょう。")
    if st.button("← AIモデルの改善へ戻る", key="compare_back"):
        _navigate("model_improve")
