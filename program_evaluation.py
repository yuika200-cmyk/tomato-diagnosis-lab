"""Private evaluation records for student program improvement, protected by Supabase RLS."""
from __future__ import annotations
from datetime import datetime
import streamlit as st
import history_cloud

TABLE='program_evaluations'
RATINGS=['改善後の方が適切','どちらも同じくらい','標準の方が適切','まだ判断できない']


def add_evaluation(program_id, program_name, model_source, category, baseline_label, improved_label, baseline_advice, improved_advice, rating, reason):
    db,user=history_cloud.client(),history_cloud.user()
    if db is None or user is None:
        raise ValueError('評価を保存するにはログインが必要です。')
    if rating not in RATINGS or not (1<=len(reason.strip())<=2000):
        raise ValueError('評価と理由を入力してください。')
    # Program ownership is checked independently from the browser state.
    owned=(db.table('program_improvements').select('id').eq('id',str(program_id))
           .eq('user_id',str(user.id)).limit(1).execute().data or [])
    if not owned:
        raise ValueError('保存したプログラムを確認できません。')
    payload=dict(user_id=str(user.id),program_id=str(program_id),program_name=str(program_name)[:80],
                 model_source=str(model_source),category=str(category),baseline_label=str(baseline_label)[:150],
                 improved_label=str(improved_label)[:150],baseline_advice=str(baseline_advice)[:2500],
                 improved_advice=str(improved_advice)[:2500],rating=rating,reason=reason.strip())
    db.table(TABLE).insert(payload).execute()


def list_evaluations(program_id):
    db,user=history_cloud.client(),history_cloud.user()
    if db is None or user is None:
        return []
    return (db.table(TABLE).select('created_at,baseline_label,improved_label,rating,reason')
            .eq('user_id',str(user.id)).eq('program_id',str(program_id))
            .order('created_at',desc=True).limit(50).execute().data or [])


def evaluation_form(program, standard_label, improved_label, standard_advice, improved_advice):
    st.markdown('#### 改善したプログラムを評価しよう')
    st.caption('実際の植物と診断結果を確認して、今回の改善が適切だったか振り返りましょう。')
    with st.form('evaluate_saved_program_v1',clear_on_submit=True):
        rating=st.radio('改善前後を比べると？',RATINGS,horizontal=False)
        reason=st.text_area('改善した理由・評価の根拠',placeholder='例：葉の状態が分かるように、確認する場所を具体的に書いた。',max_chars=2000)
        sent=st.form_submit_button('この診断の評価を保存する',type='primary',use_container_width=True)
    if sent:
        try:
            add_evaluation(program['id'],program.get('name',''),program.get('model_source',''),
                           program.get('category',''),standard_label,improved_label,
                           standard_advice,improved_advice,rating,reason)
        except Exception as exc:
            st.error('評価を保存できませんでした。ログイン状態とSupabaseの設定を確認してください。')
        else:
            st.success('評価を保存しました。「保存したプログラム」から振り返れます。')


def history_section(program_id):
    with st.expander('これまでの評価を見る'):
        try:
            rows=list_evaluations(program_id)
        except Exception:
            st.error('評価履歴を読み込めませんでした。')
            return
        if not rows:
            st.caption('このプログラムの評価はまだありません。')
            return
        from datetime import timezone, timedelta
        for item in rows:
            try:
                dt=datetime.fromisoformat(str(item.get('created_at','')).replace('Z','+00:00'))
                date=dt.astimezone(timezone(timedelta(hours=9))).strftime('%Y/%m/%d %H:%M')
            except Exception:
                date='保存日時不明'
            st.markdown(f'**{date}｜{item.get("rating", "")}**')
            st.write(f'標準：{item.get("baseline_label", "")} ／ 改善：{item.get("improved_label", "")}')
            st.write(str(item.get('reason','')))
            st.divider()
