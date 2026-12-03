"""Permission-controlled distribution of editable Teachable Machine .tm projects.

The original owner is the only writer. Publicly reusable projects are downloadable
by authenticated students for editing as independent copies in Teachable Machine.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from io import BytesIO
from uuid import uuid4
import json
import logging
import zipfile

import streamlit as st
import history_cloud

TABLE = 'tm_edit_projects'
BUCKET = 'tm-edit-projects'
MAX_FILE_BYTES = 45 * 1024 * 1024
MAX_UNPACKED_BYTES = 150 * 1024 * 1024
LOGGER = logging.getLogger(__name__)


def _date(v):
    try:
        from zoneinfo import ZoneInfo
        d = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(ZoneInfo('Asia/Tokyo')).strftime('%Y/%m/%d %H:%M')
    except (ValueError, TypeError):
        return '不明'


def _validate_tm(data: bytes) -> None:
    if not data or len(data) > MAX_FILE_BYTES:
        raise ValueError('プロジェクトファイルは45MB以下にしてください。')
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > 15000 or sum(x.file_size for x in files) > MAX_UNPACKED_BYTES:
                raise ValueError('プロジェクトが大きすぎます。')
            for item in files:
                if item.filename.startswith('/') or '..' in item.filename.split('/') or '\\' in item.filename:
                    raise ValueError('安全でないファイル名が含まれています。')
                if item.flag_bits & 0x1:
                    raise ValueError('パスワード付きファイルは利用できません。')
            if 'manifest.json' not in archive.namelist():
                raise ValueError('Teachable Machineのmanifest.jsonがありません。')
            if archive.getinfo('manifest.json').file_size > 1024 * 1024:
                raise ValueError('プロジェクト情報が大きすぎます。')
            manifest = json.loads(archive.read('manifest.json').decode('utf-8-sig'))
            if not isinstance(manifest, dict) or manifest.get('type') != 'image':
                raise ValueError('画像分類用のTeachable Machineプロジェクトを指定してください。')
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('正しいTeachable Machineの.tmファイルを選んでください。') from exc


def _load(db, user_id):
    mine = (db.table(TABLE).select('*').eq('owner_id', user_id)
            .order('created_at', desc=True).limit(100).execute().data or [])
    shared = (db.table(TABLE).select('*').eq('allow_reuse', True)
              .neq('owner_id', user_id).order('created_at', desc=True)
              .limit(100).execute().data or [])
    return mine, shared


def _goto(page):
    st.session_state.page = page
    st.session_state.force_scroll_top = True
    st.rerun()


def show(embedded: bool = False):
    st.markdown('''<style>
    div[data-testid="stMainBlockContainer"]:has(.tm-sharing-header){max-width:970px!important}
    .tm-sharing-header{font-size:24px;font-weight:850;color:#173b2b;margin:3px 0 8px}
    .tm-sharing-section-title{font-size:15px;font-weight:750;color:#173b2b;margin:9px 0 6px;line-height:1.45}
    .tm-sharing-caption{font-size:13px;color:#64766c;margin-bottom:17px}
    .tm-sharing-card{border:1px solid #dce9df;border-radius:12px;background:#fff;padding:13px 16px}
    .tm-sharing-name{font-size:15px;font-weight:750;color:#173b2b}
    .tm-sharing-date{font-size:12px;color:#64766c;margin-top:3px}
    [class*="st-key-tmshare"] button{border-radius:9px!important;font-size:14px!important;box-shadow:none!important}
    /* 公開設定ボタン：有効時は緑に白文字、変更なしで無効時も読みやすく */
    [class*="st-key-tmshare_update_"] button:not(:disabled){
        background:#3D8162!important;border:1px solid #3D8162!important;
        color:#FFFFFF!important;opacity:1!important;
    }
    [class*="st-key-tmshare_update_"] button:not(:disabled) p,
    [class*="st-key-tmshare_update_"] button:not(:disabled) span{
        color:#FFFFFF!important;opacity:1!important;
    }
    [class*="st-key-tmshare_update_"] button:disabled{
        background:#F1F6F2!important;border:1px solid #C8D9CF!important;
        color:#536D5E!important;opacity:1!important;cursor:not-allowed!important;
    }
    [class*="st-key-tmshare_update_"] button:disabled p,
    [class*="st-key-tmshare_update_"] button:disabled span{
        color:#536D5E!important;opacity:1!important;
    }
    /* 編集用データ保存フォームの送信ボタンもアプリの緑色に統一 */
    div[data-testid="stFormSubmitButton"] button[kind="primary"]{
        background-color:#3D8162!important;
        border-color:#3D8162!important;
        color:#FFFFFF!important;
        border-radius:9px!important;
        font-weight:650!important;
    }
    div[data-testid="stFormSubmitButton"] button[kind="primary"]:hover{
        background-color:#326B51!important;
        border-color:#326B51!important;
        color:#FFFFFF!important;
    }
    div[data-testid="stFormSubmitButton"] button[kind="primary"] p,
    div[data-testid="stFormSubmitButton"] button[kind="primary"] span{
        color:#FFFFFF!important;
    }
    </style>''', unsafe_allow_html=True)
    if not embedded:
        st.markdown(
            '<div class="tm-sharing-header">AIモデルの編集用データを共有する</div>'
            '<div class="tm-sharing-caption">公開を許可した場合だけ、ほかの生徒が学習用データを取得し、自分のコピーとして再学習できます。</div>',
            unsafe_allow_html=True,
        )
    try:
        db, user = history_cloud.client(), history_cloud.user()
    except Exception:
        db, user = None, None
    if db is None or user is None:
        st.info('この機能はログインが必要です。')
        if st.button('ログイン・登録', key='tmshare_login'):
            _goto('account')
        return
    uid = str(user.id)
    st.markdown('<div class="tm-sharing-section-title">' + ('編集用プロジェクト（.tm）を保存する' if embedded else '① 自分のモデルを保存する') + '</div>', unsafe_allow_html=True)
    st.caption('Teachable Machineのメニューから「Download project as file」で.tmファイルを保存してください。')
    with st.form('tm_edit_project_upload', clear_on_submit=True):
        name = st.text_input('モデル名', max_chars=80, placeholder='例：葉の黄化を追加したモデル')
        model_type = st.selectbox('種類', ['株全体', '葉', '実'])
        project = st.file_uploader('編集用データ（.tm）', type=['tm'])
        permission = st.radio('ほかの人による編集用データの利用', ['許可しない（本人のみ）', '許可する（ほかの生徒もコピーして編集できる）'], horizontal=False)
        submitted = st.form_submit_button('編集用データを保存する', type='primary', use_container_width=True)
    if submitted:
        try:
            title = name.strip()
            if not title or project is None:
                raise ValueError('モデル名と.tmファイルを指定してください。')
            data = project.getvalue()
            _validate_tm(data)
            share = permission.startswith('許可する')
            path = f'{uid}/{uuid4().hex}.tm'
            db.storage.from_(BUCKET).upload(path, data, file_options={'content-type':'application/octet-stream', 'upsert':'false'})
            try:
                result = (db.table(TABLE).insert({
                    'owner_id': uid, 'name': title, 'model_type': model_type,
                    'storage_path': path, 'size_bytes': len(data), 'allow_reuse': share
                }).select('id').execute())
                if not result.data:
                    raise RuntimeError('保存の確認ができませんでした。')
            except Exception:
                try:
                    db.storage.from_(BUCKET).remove([path])
                except Exception:
                    LOGGER.exception('Unable to clean up uploaded project')
                raise
            st.success('編集用モデルを保存しました。')
        except ValueError as exc:
            st.warning(str(exc))
        except Exception:
            LOGGER.exception('TM project upload failed')
            st.error('保存できませんでした。Supabaseのテーブル・Storageバケット・権限を確認してください。')

    st.divider()
    st.markdown('<div class="tm-sharing-section-title">' + ('自分が保存したモデル' if embedded else '② 自分が保存したモデル') + '</div>', unsafe_allow_html=True)
    try:
        mine, shared = _load(db, uid)
    except Exception:
        LOGGER.exception('Unable to list TM projects')
        st.error('モデルの一覧を読み込めません。Supabaseの設定を確認してください。')
        mine, shared = [], []
    if not mine:
        st.caption('まだ保存したモデルはありません。')
    for row in mine:
        rid = str(row['id'])
        with st.container(border=True):
            st.markdown(f'<div class="tm-sharing-name">{escape(row["name"])}</div>'
                        f'<div class="tm-sharing-date">{escape(row["model_type"])} ・ 保存：{_date(row["created_at"])}</div>', unsafe_allow_html=True)
            current = bool(row.get('allow_reuse'))
            st.caption('編集用データの共有：' + ('許可中' if current else '本人のみ'))
            permission_value = st.checkbox('ほかの生徒によるコピー・編集を許可する', value=current, key=f'tmshare_perm_{rid}')
            a, b = st.columns(2)
            with a:
                if st.button('公開設定を保存', key=f'tmshare_update_{rid}', disabled=permission_value==current, use_container_width=True):
                    try:
                        resp = (db.table(TABLE).update({'allow_reuse':permission_value})
                                .eq('id',rid).eq('owner_id',uid).select('id,allow_reuse').execute())
                        if len(resp.data or []) != 1:
                            raise RuntimeError('No matching row')
                        st.rerun()
                    except Exception:
                        LOGGER.exception('Unable to update TM sharing permission')
                        st.error('設定を変更できませんでした。')
            with b:
                try:
                    contents = db.storage.from_(BUCKET).download(row['storage_path'])
                except Exception:
                    LOGGER.exception('TM download failed')
                    st.error('ファイルを取得できません。')
                else:
                    st.download_button('自分のプロジェクトを取得', data=contents,
                                       file_name=f'project_{rid[:8]}.tm', mime='application/octet-stream',
                                       key=f'tmshare_download_own_{rid}', use_container_width=True)
            if st.button('このモデルを削除', key=f'tmshare_delete_{rid}'):
                st.session_state.tmshare_delete_id = rid
            if st.session_state.get('tmshare_delete_id') == rid:
                st.warning('この編集用データを削除します。取り消せません。')
                if st.button('削除を確定する', key=f'tmshare_confirm_{rid}'):
                    try:
                        removed = (db.table(TABLE).delete().eq('id',rid).eq('owner_id',uid)
                                   .select('id').execute().data or [])
                        if len(removed) != 1:
                            raise RuntimeError('Cannot delete row')
                        try:
                            db.storage.from_(BUCKET).remove([row['storage_path']])
                        except Exception:
                            LOGGER.exception('Storage cleanup failed')
                        st.session_state.pop('tmshare_delete_id',None)
                        st.rerun()
                    except Exception:
                        LOGGER.exception('TM project delete failed')
                        st.error('削除できませんでした。')
                if st.button('キャンセル', key=f'tmshare_cancel_{rid}'):
                    st.session_state.pop('tmshare_delete_id',None)
                    st.rerun()

    st.divider()
    st.markdown('<div class="tm-sharing-section-title">' + ('共有が許可されたモデル' if embedded else '③ ほかの人が編集を許可したモデル') + '</div>', unsafe_allow_html=True)
    st.caption('取得した.tmファイルをTeachable Machineで開き、自分のコピーとして編集・再学習してください。')
    if not shared:
        st.caption('現在共有されている編集用モデルはありません。')
    for row in shared:
        rid = str(row['id'])
        with st.container(border=True):
            st.markdown(f'<div class="tm-sharing-name">{escape(row["name"])}</div>'
                        f'<div class="tm-sharing-date">{escape(row["model_type"])} ・ 保存：{_date(row["created_at"])}</div>', unsafe_allow_html=True)
            try:
                contents = db.storage.from_(BUCKET).download(row['storage_path'])
            except Exception:
                LOGGER.exception('Shared TM download failed')
                st.error('取得できません。公開設定を確認してください。')
            else:
                st.download_button('編集用コピーを取得する', data=contents,
                                   file_name=f'shared_{rid[:8]}.tm', mime='application/octet-stream',
                                   key=f'tmshare_download_shared_{rid}', use_container_width=True)
    st.caption('注意：公開した.tmファイルには学習用画像が含まれます。人物・個人情報を含む画像や、公開許可のない写真はアップロードしないでください。')
    if not embedded and st.button('← AIモデルの改善へ戻る', key='tmshare_back'):
        _goto('model_improve')
