-- Saca las funciones auxiliares del esquema expuesto por la API (aviso del asesor de seguridad)
create schema if not exists interno;
grant usage on schema interno to authenticated;
alter function public.es_admin() set schema interno;
alter function public.comprobar_plazas() set schema interno;
revoke all on function interno.es_admin() from public, anon;
grant execute on function interno.es_admin() to authenticated;
revoke all on function interno.comprobar_plazas() from public, anon, authenticated;
comment on table public.app_admin is 'Sin políticas a propósito: solo se gestiona desde el panel de Supabase.';
