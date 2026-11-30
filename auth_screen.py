"""画面表示専用の認証UI。既存 history_cloud.py の認証処理を再利用する。"""
import httpx
import time
import streamlit as st
import history_cloud as auth


def _go(view):
    st.session_state.login_view = view
    st.rerun()


def _user_with_refresh():
    """Try to refresh an expired Supabase session on this Streamlit connection.

    This does not persist login across browser reloads or new WebSocket sessions.
    """
    current = auth.user()
    if current is not None:
        return current
    try:
        db = auth.client()
        if db is None:
            return None
        stored = db.auth.get_session()
        session = getattr(stored, "session", stored)
        refresh_token = getattr(session, "refresh_token", None)
        if refresh_token:
            db.auth.refresh_session(refresh_token)
            return auth.user()
    except Exception:
        # Session may be absent, revoked or network unavailable.
        import logging
        logging.getLogger(__name__).warning("Could not restore the existing login session", exc_info=True)
    return None


def show():
    # OAuth/パスワード復旧は既存コードのPKCE処理に委譲する。
    if not auth.configured():
        st.info('現在、ログイン機能は準備中です。診断はログインなしで利用できます。')
        return
    auth._google_callback()
    auth._recovery_callback()

    # ログイン画面でのみ適用する専用デザイン。既存のグローバルボタンCSSより後に読み込む。
    st.markdown("""
    <style>
    /* マーカーを含む表示中だけ適用。標準ボタンの大きすぎる装飾を上書きする */
    .login-view-marker {height:12px; margin:0; padding:0;}
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) {
        padding-top: 0.15rem !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stVerticalBlock"] {
        gap: .85rem !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stForm"] {
        border: 0 !important; padding: 0 !important; margin:0 !important;
    }
    .login-heading {text-align:center;font-size:28px;font-weight:850;color:#174b32;margin:18px 0 12px;line-height:1.45;}
    .login-explain {text-align:center;color:#64746a;font-size:14px;margin:0 0 18px;line-height:1.75;}
    .login-foot {text-align:center;color:#728079;font-size:13px;margin:12px 0 4px;}
    /* 標準 Streamlit の primary の赤色が残ってしまう問題を確実に回避 */
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stFormSubmitButton"] button,
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stFormSubmitButton"] button[kind],
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stFormSubmitButton"] button[data-testid] {
        background:#278c48 !important;background-image:none !important;
        color:#fff !important;border:1px solid #278c48 !important;
        box-shadow:none !important;border-radius:10px !important;
        min-height:44px !important;height:44px !important;
        font-size:16px !important;font-weight:750 !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) [data-testid="stFormSubmitButton"] button:hover {
        background:#1f793c !important;color:#fff !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_google_start button {
        background:#278c48 !important;background-image:none !important;
        border:1px solid #278c48 !important;color:#ffffff !important;
        border-radius:10px !important;box-shadow:none !important;
        min-height:44px !important;height:44px !important;
        font-size:15px !important;font-weight:750 !important;white-space:nowrap !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_google_start button:hover {
        background:#1f793c !important;border-color:#1f793c !important;color:white !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_go_register button,
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_go_reset button,
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_register_back button,
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-auth_reset_back button {
        background:transparent !important;background-image:none !important;
        border:0 !important;color:#607169 !important;box-shadow:none !important;
        min-height:32px !important;font-size:13px !important;font-weight:500 !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) input {font-size:16px !important;}
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-account_home_link button {
        background:transparent !important;background-image:none !important;
        border:0 !important;color:#68776e !important;box-shadow:none !important;
        min-height:30px !important;height:30px !important;font-size:13px !important;
        font-weight:500 !important;white-space:nowrap !important;
    }
    /* マイページのログアウトは控えめなグレー文字 */
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-account_logout button,
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-account_logout button[kind] {
        background:transparent !important;background-image:none !important;
        border:0 !important;color:#68776e !important;box-shadow:none !important;
        font-size:13px !important;font-weight:500 !important;
        min-height:32px !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .st-key-account_logout button:hover {
        background:#f2f4f2 !important;color:#536259 !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .stLinkButton a {
        background:#278c48 !important;background-image:none !important;
        border:1px solid #278c48 !important;color:#fff !important;
        border-radius:10px !important;box-shadow:none !important;
        min-height:44px !important;font-size:15px !important;
        font-weight:750 !important;text-decoration:none !important;
    }
    [data-testid="stMainBlockContainer"]:has(.login-view-marker) .stLinkButton a:hover {
        background:#1f793c !important;border-color:#1f793c !important;color:#fff !important;
    }
    </style>
    <div class="login-view-marker"></div>
    """,unsafe_allow_html=True)
    # PCではフォームをやや細く、スマホでは自然に全幅表示
    _, center, _ = st.columns([1, 1.7, 1], gap='small')
    with center:
        if st.session_state.get('history_password_recovery'):
            st.markdown('<div class="login-heading">新しいパスワードの設定</div>',unsafe_allow_html=True)
            auth._recovery_form()
            return
        if st.session_state.pop('history_password_reset_success', False):
            st.success('パスワードを変更しました。新しいパスワードでログインしてください。')
        current = _user_with_refresh()
        if current:
            st.markdown('<div class="login-heading">マイページ</div>',unsafe_allow_html=True)
            st.success('ログイン中')
            st.caption('アカウントの確認やログアウトができます。')
            if st.button('ホーム画面に戻る',use_container_width=True,key='account_history'):
                st.session_state.page='home'; st.session_state.force_scroll_top=True; st.rerun()
            if st.button('ログアウト',use_container_width=True,key='account_logout'):
                try:
                    auth.client().auth.sign_out()
                    st.session_state.pop('history_google_url',None)
                    st.session_state.page='home'
                    st.rerun()
                except Exception as exc:
                    auth._show_auth_error(exc)
            return
        view=st.session_state.get('login_view','login')
        headings={'login':'ログイン','register':'新規登録','reset':'パスワードの再設定'}
        subtexts={'login':'ログインすると、診断結果や観察メモを保存できます。',
                  'register':'アカウントを作成して、成長の記録を残しましょう。',
                  'reset':'登録したメールアドレスを入力してください。'}
        st.markdown(f'<div class="login-heading">{headings.get(view,"ログイン")}</div>',unsafe_allow_html=True)
        st.markdown(f'<div class="login-explain">{subtexts.get(view,subtexts["login"])}</div>',unsafe_allow_html=True)
        if view!='reset':
            # OAuth link is generated once, then reused during normal Streamlit reruns.
            # Expire it before the server-side PKCE verifier expires (10 minutes).
            created = st.session_state.get('history_google_url_created', 0)
            if (not st.session_state.get('history_google_url')
                    or time.monotonic() - created > 480):
                try:
                    st.session_state.history_google_url = auth._make_google_link()
                    st.session_state.history_google_url_created = time.monotonic()
                except Exception as exc:
                    st.session_state.pop('history_google_url', None)
                    st.caption('Googleログインを準備できませんでした。画面を更新してお試しください。')
            if st.session_state.get('history_google_url'):
                st.link_button('Googleでログイン・登録', st.session_state.history_google_url,
                               use_container_width=True)
            st.caption('またはメールアドレスで')
        if view=='login':
            with st.form('auth_login_form'):
                email=st.text_input('メールアドレス',placeholder='example@email.com',key='auth_login_email')
                password=st.text_input('パスワード',type='password',key='auth_login_password')
                submitted=st.form_submit_button('ログインする',use_container_width=True)
            if submitted:
                if not email.strip() or not password:
                    st.warning('メールアドレスとパスワードを入力してください。')
                else:
                    try:
                        response=auth.client().auth.sign_in_with_password({'email':email.strip(),'password':password})
                        if not response.session: st.warning('ログインセッションを取得できませんでした。')
                        else:
                            st.session_state.page='home'; st.session_state.pop('history_signup_notice',None); st.rerun()
                    except Exception as exc: auth._show_auth_error(exc)
            a,b=st.columns(2)
            with a:
                if st.button('新規登録はこちら',use_container_width=True,key='auth_go_register'): _go('register')
            with b:
                if st.button('パスワードを忘れた方',use_container_width=True,key='auth_go_reset'): _go('reset')
        elif view=='register':
            if st.session_state.get('history_signup_notice'):
                st.success('登録手続きを受け付けました。初めて登録する方は確認メールをご確認ください。')
                st.info('すでに登録済みの場合は、新規登録せずログインしてください。')
            with st.form('auth_register_form'):
                email=st.text_input('メールアドレス',placeholder='example@email.com',key='auth_register_email')
                password=st.text_input('パスワード（8文字以上）',type='password',key='auth_register_password')
                again=st.text_input('パスワード（確認）',type='password',key='auth_register_password_again')
                submitted=st.form_submit_button('アカウントを作成',use_container_width=True)
            if submitted:
                if not email.strip() or '@' not in email: st.warning('メールアドレスを確認してください。')
                elif len(password)<8: st.warning('パスワードは8文字以上で入力してください。')
                elif password != again: st.warning('確認用パスワードが一致しません。')
                else:
                    try:
                        result=auth.client().auth.sign_up({'email':email.strip(),'password':password})
                        if result.session: st.session_state.page='home'
                        else: st.session_state.history_signup_notice=True
                        st.rerun()
                    except Exception as exc: auth._show_signup_error(exc)
            if st.button('ログイン画面に戻る',use_container_width=True,key='auth_register_back'): _go('login')
        else:
            with st.form('auth_reset_form'):
                email=st.text_input('登録したメールアドレス',placeholder='example@email.com',key='auth_recovery_email')
                submitted=st.form_submit_button('再設定メールを送信',use_container_width=True)
            if submitted:
                if not email.strip() or '@' not in email: st.warning('メールアドレスを確認してください。')
                else:
                    try:
                        auth._send_recovery_email(email.strip())
                        st.info('登録済みのアドレスなら再設定メールが届きます。メールのリンクをご確認ください。')
                    except httpx.HTTPStatusError as exc:
                        if exc.response.status_code==429: st.warning('送信回数の上限に達しました。時間を空けてお試しください。')
                        else: st.error('再設定メールを送信できませんでした。')
                    except Exception as exc: auth._show_auth_error(exc)
            if st.button('ログイン画面に戻る',use_container_width=True,key='auth_reset_back'): _go('login')
        st.markdown('<div class="login-foot">診断だけならログインは不要です。</div>',unsafe_allow_html=True)
        # 確認用のバージョン表示は削除
