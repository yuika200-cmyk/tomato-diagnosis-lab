-- Supabase SQL Editor で一度だけ実行する。既存テーブルは変更しない。
create table if not exists public.program_improvements (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 80),
  model_identity text not null,
  model_source text not null check (model_source in ('standard','registered')),
  model_registration_id text,
  category text not null check (category in ('全体','葉','実')),
  mode text not null check (mode in ('advice','conditions')),
  labels jsonb not null default '[]'::jsonb,
  advice_map jsonb not null default '{}'::jsonb,
  code text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint program_improvements_code_limit check (char_length(code) <= 16000),
  constraint program_improvements_identity_limit check (char_length(model_identity) <= 128)
);
create index if not exists program_improvements_owner_updated
  on public.program_improvements(user_id, updated_at desc);
alter table public.program_improvements enable row level security;

drop policy if exists "program_improvements_select_own" on public.program_improvements;
create policy "program_improvements_select_own" on public.program_improvements
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "program_improvements_insert_own" on public.program_improvements;
create policy "program_improvements_insert_own" on public.program_improvements
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists "program_improvements_update_own" on public.program_improvements;
create policy "program_improvements_update_own" on public.program_improvements
  for update to authenticated using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));
drop policy if exists "program_improvements_delete_own" on public.program_improvements;
create policy "program_improvements_delete_own" on public.program_improvements
  for delete to authenticated using (user_id = (select auth.uid()));

grant select, insert, update, delete on public.program_improvements to authenticated;
