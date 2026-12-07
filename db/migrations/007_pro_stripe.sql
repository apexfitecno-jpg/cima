-- Modo Pro: suscripción pagada con Stripe y análisis corporal solo para Pro.
-- Solo añade columnas, funciones y restricciones; no borra ni cambia datos.

-- 1) Enlace con Stripe (lo rellena la función stripe-webhook; nadie más escribe aquí)
alter table public.suscripcion
    add column stripe_customer_id text,
    add column stripe_subscription_id text unique;

-- 2) ¿Tiene el usuario el Pro activo? (pagado y dentro del periodo)
create or replace function interno.es_pro(u uuid) returns boolean
    language sql stable security definer set search_path = public
as $$ select exists (select 1 from public.suscripcion
                     where id_usuario = u and estado = 'activa'
                       and (fecha_fin is null or fecha_fin >= current_date)) $$;
revoke all on function interno.es_pro(uuid) from public, anon;
grant execute on function interno.es_pro(uuid) to authenticated;

-- 3) Solo un usuario Pro puede guardar análisis corporales (comprobado en la base, no solo en la app)
create policy analisis_solo_pro on public.analisis_corporal as restrictive for insert to authenticated
    with check (interno.es_pro(auth.uid()));

-- 4) Tope de gasto en IA: máximo 20 análisis por usuario y mes
create or replace function interno.limite_analisis() returns trigger
    language plpgsql security definer set search_path = public
as $$
begin
    if (select count(*) from analisis_corporal
        where id_usuario = new.id_usuario
          and date_trunc('month', fecha) = date_trunc('month', new.fecha)) >= 20 then
        raise exception 'Has llegado al máximo de 20 análisis este mes.' using errcode = 'check_violation';
    end if;
    return new;
end $$;
revoke all on function interno.limite_analisis() from public, anon, authenticated;
create trigger trg_limite_analisis before insert on public.analisis_corporal
    for each row execute function interno.limite_analisis();
