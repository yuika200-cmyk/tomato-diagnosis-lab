"""Run a user-registered Teachable Machine model in a browser component.
Only classification scores are returned to Python; user-supplied Python is never executed.
"""
from __future__ import annotations
import base64
import hashlib
import io
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps
from model_registry import validate_model_url

_FRONTEND = Path(__file__).resolve().parent / 'registered_inference_ui'
# Do not crash the entire app during import when the frontend directory
# has not yet been deployed. Diagnose the missing deployment file on use.
def _load_component():
    if not (_FRONTEND / 'index.html').is_file():
        raise FileNotFoundError(
            '改善AIモデル用の画面ファイルが見つかりません。'
            'GitHub に registered_inference_ui/index.html を配置してください。'
        )
    return components.declare_component(
        'tomato_registered_inference_v1', path=str(_FRONTEND)
    )


def predict(image_bytes: bytes, model_url: str, model_id: str) -> dict | None:
    """Return {label,score,class_scores} when the browser has completed inference."""
    valid_url = validate_model_url(model_url)
    if len(image_bytes) > 10 * 1024 * 1024:
        raise ValueError('写真は10MB以下にしてください。')
    with Image.open(io.BytesIO(image_bytes)) as original:
        original.load()
        if original.width * original.height > 25_000_000:
            raise ValueError('写真の解像度が大きすぎます。')
        photo = ImageOps.exif_transpose(original).convert('RGB')
        photo.thumbnail((512, 512), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        photo.save(out, format='JPEG', quality=84)
    jpeg = out.getvalue()
    photo_hash = hashlib.sha256(jpeg).hexdigest()[:20]
    expected = f'{model_id}:{photo_hash}'
    component = _load_component()
    value = component(
        model_url=valid_url,
        image_base64=base64.b64encode(jpeg).decode('ascii'),
        identity=expected,
        key=f'tomato_infer_{expected}',
        default=None,
    )
    if not isinstance(value, dict) or value.get('identity') != expected:
        return None
    scores = value.get('class_scores')
    if not isinstance(scores, list) or not (1 <= len(scores) <= 60):
        return None
    clean = []
    for item in scores:
        if not isinstance(item, dict):
            return None
        label, score = str(item.get('label', '')), item.get('score')
        if not label or len(label) > 150 or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            return None
        clean.append({'label': label, 'score': float(score)})
    best = max(clean, key=lambda x: x['score'])
    return {'label': best['label'], 'score': best['score'], 'class_scores': clean}
