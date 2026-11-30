-- Supabase > SQL Editor で実行してください。
-- 既存データは削除せず、公開設定の保存・公開閲覧を許可します。
ALTER TABLE public.model_registrations
  ADD COLUMN IF NOT EXISTS is_public boolean NOT NULL DEFAULT false;

ALTER TABLE public.model_registrations ENABLE ROW LEVEL SECURITY;

-- PostgreSQL のテーブル権限: RLS が必ず適用されるため、
-- anon は公開行のみ、authenticated は所有者の行と公開行のみ取得できます。
GRANT SELECT ON public.model_registrations TO anon, authenticated;
GRANT UPDATE (is_public) ON public.model_registrations TO authenticated;

DROP POLICY IF EXISTS "public_read_shared_models" ON public.model_registrations;
CREATE POLICY "public_read_shared_models"
ON public.model_registrations FOR SELECT TO anon, authenticated
USING (is_public = true);

DROP POLICY IF EXISTS "owner_read_models" ON public.model_registrations;
CREATE POLICY "owner_read_models"
ON public.model_registrations FOR SELECT TO authenticated
USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "owner_update_models" ON public.model_registrations;
CREATE POLICY "owner_update_models"
ON public.model_registrations FOR UPDATE TO authenticated
USING (auth.uid() = user_id)
WITH CHECK (auth.uid() = user_id);

-- 既存の INSERT / DELETE ポリシーは変更しません。
-- 現在の公開設定を確認（SQL Editor は管理者権限のため全件が表示されます）。
SELECT id, name, is_public FROM public.model_registrations ORDER BY created_at DESC LIMIT 20;
