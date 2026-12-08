-- Resumen automático de sesiones antiguas (petición del usuario, 08/12/2026).
-- Cuando una sesión tiene más de 3 meses se conserva: la sesión (fecha, hora, nombre, duración,
-- notas) y, por cada ejercicio, el peso máximo y los kg movidos. Se BORRAN sus series
-- (repeticiones, nº de serie, RPE) y las series planificadas de eventos de más de 3 meses.
-- Montaña, logros, progreso y récords siguen dando los mismos valores porque suman lo resumido.

-- 1) Resumen por sesión y ejercicio (solo lo escribe la función de resumen)
create table public.sesion_ejercicio_resumen (
    id_sesion     bigint not null references public.sesion on delete cascade,
    id_ejercicio  bigint not null references public.ejercicio on delete restrict,
    kg_max        numeric(6,2) check (kg_max >= 0),
    volumen_kg    numeric(12,2) not null default 0 check (volumen_kg >= 0),
    primary key (id_sesion, id_ejercicio)
);
create index on public.sesion_ejercicio_resumen (id_ejercicio);
alter table public.sesion add column resumida_en timestamptz;

alter table public.sesion_ejercicio_resumen enable row level security;
create policy resumen_propio on public.sesion_ejercicio_resumen for select to authenticated
    using (exists (select 1 from public.sesion s where s.id_sesion = sesion_ejercicio_resumen.id_sesion
                   and s.id_usuario = auth.uid()));
create policy resumen_compartido on public.sesion_ejercicio_resumen for select to authenticated
    using (interno.sesion_compartida(id_sesion));
grant select on public.sesion_ejercicio_resumen to authenticated;
revoke all on public.sesion_ejercicio_resumen from anon;

-- 2) Vista unificada por sesión y ejercicio: detalle (series) + resumen
create view public.v_ejercicio_sesion with (security_invoker = true) as
with base as (
    select se.id_sesion, se.id_usuario, se.fecha, se.hora_inicio, s.id_ejercicio,
           max(s.kg) as kg_max, coalesce(sum(s.repeticiones * s.kg), 0) as volumen_kg,
           count(*) as n_series, false as resumida
    from public.serie s join public.sesion se using (id_sesion)
    group by se.id_sesion, s.id_ejercicio
    union all
    select se.id_sesion, se.id_usuario, se.fecha, se.hora_inicio, r.id_ejercicio,
           r.kg_max, r.volumen_kg, null::bigint, true
    from public.sesion_ejercicio_resumen r join public.sesion se using (id_sesion)
)
select b.*, e.nombre as ejercicio, e.grupo_muscular,
       (b.kg_max is not null and not exists (
            select 1 from base b2
            where b2.id_usuario = b.id_usuario and b2.id_ejercicio = b.id_ejercicio
              and b2.kg_max >= b.kg_max
              and (b2.fecha, coalesce(b2.hora_inicio, time '00:00'), b2.id_sesion)
                < (b.fecha, coalesce(b.hora_inicio, time '00:00'), b.id_sesion))) as es_record
from base b join public.ejercicio e using (id_ejercicio);
grant select on public.v_ejercicio_sesion to authenticated;

-- 3) Récords por serie: también cuentan los máximos de las sesiones ya resumidas
create or replace view public.v_serie with (security_invoker = true) as
select s.*, se.id_usuario, se.fecha, e.nombre as ejercicio,
       (s.kg is not null
        and not exists (
            select 1 from public.serie s2 join public.sesion se2 using (id_sesion)
             where se2.id_usuario = se.id_usuario and s2.id_ejercicio = s.id_ejercicio
               and s2.kg >= s.kg
               and (se2.fecha, coalesce(se2.hora_inicio, time '00:00'), s2.id_sesion, s2.numero_serie)
                 < (se.fecha, coalesce(se.hora_inicio, time '00:00'), s.id_sesion, s.numero_serie))
        and not exists (
            select 1 from public.sesion_ejercicio_resumen r join public.sesion se3 using (id_sesion)
             where se3.id_usuario = se.id_usuario and r.id_ejercicio = s.id_ejercicio
               and r.kg_max >= s.kg
               and (se3.fecha, coalesce(se3.hora_inicio, time '00:00'), se3.id_sesion)
                 < (se.fecha, coalesce(se.hora_inicio, time '00:00'), s.id_sesion))
       ) as es_record
from public.serie s
join public.sesion se using (id_sesion)
join public.ejercicio e using (id_ejercicio);

-- 4) Función que resume (idempotente: una sesión ya resumida no se toca)
create or replace function interno.resumir_sesiones_antiguas(meses int default 3) returns integer
    language plpgsql security definer set search_path = public
as $$
declare
    limite date := current_date - make_interval(months => meses);
    n integer;
begin
    drop table if exists _a_resumir;
    create temp table _a_resumir on commit drop as
        select se.id_sesion from sesion se
        where se.fecha < limite and se.resumida_en is null
          and exists (select 1 from serie s where s.id_sesion = se.id_sesion);

    -- Antes de borrar detalle: conceder los logros que ya se cumplen (p. ej. «Superación»
    -- dentro de una sesión), para que nadie los pierda al resumir.
    insert into usuario_logro (id_usuario, id_logro)
    select u.id_usuario, l.id_logro
    from (select distinct se.id_usuario from sesion se join _a_resumir a using (id_sesion)) u
    join logro l on l.codigo in (select interno.logros_cumplidos(u.id_usuario))
    on conflict do nothing;

    insert into sesion_ejercicio_resumen (id_sesion, id_ejercicio, kg_max, volumen_kg)
    select s.id_sesion, s.id_ejercicio, max(s.kg), coalesce(sum(s.repeticiones * s.kg), 0)
    from serie s join _a_resumir a using (id_sesion)
    group by s.id_sesion, s.id_ejercicio
    on conflict (id_sesion, id_ejercicio) do nothing;

    delete from serie s using _a_resumir a where s.id_sesion = a.id_sesion;
    update sesion se set resumida_en = now() from _a_resumir a where se.id_sesion = a.id_sesion;
    get diagnostics n = row_count;

    -- Series planificadas de eventos antiguos: ya no sirven
    delete from evento_serie es using evento ev
    where es.id_evento = ev.id_evento and ev.fecha < limite;
    return n;
end $$;
revoke all on function interno.resumir_sesiones_antiguas(int) from public, anon, authenticated;

-- 5) Logros: también cuentan las sesiones resumidas
create or replace function interno.logros_cumplidos(u uuid) returns setof text
    language sql stable security definer set search_path = public
as $$
  with mis as (
      select b.id_sesion, b.id_ejercicio, b.kg_max, b.volumen_kg, b.fecha, b.hora_inicio from (
          select se.id_sesion, s.id_ejercicio, max(s.kg) kg_max, coalesce(sum(s.repeticiones * s.kg), 0) volumen_kg,
                 se.fecha, se.hora_inicio
          from serie s join sesion se using (id_sesion) where se.id_usuario = u
          group by se.id_sesion, s.id_ejercicio
          union all
          select se.id_sesion, r.id_ejercicio, r.kg_max, r.volumen_kg, se.fecha, se.hora_inicio
          from sesion_ejercicio_resumen r join sesion se using (id_sesion) where se.id_usuario = u) b),
  -- marca superada dentro de una sesión con detalle (p. ej. 60 → 62,5 en la misma sesión)
  dentro as (
      select exists (select 1 from serie a join sesion sa using (id_sesion)
                     where sa.id_usuario = u and a.kg is not null and a.kg > (
                         select max(b.kg) from serie b join sesion sb using (id_sesion)
                         where sb.id_usuario = u and b.id_ejercicio = a.id_ejercicio
                           and (sb.fecha, b.id_serie) < (sa.fecha, a.id_serie))) as ok),
  dias as (select distinct fecha from mis),
  islas as (select fecha - (row_number() over (order by fecha))::int as grupo from dias),
  datos as (
      select (select count(*) from mis) as n_bloques,
             (select count(distinct id_sesion) from mis) as n_sesiones,
             (select coalesce(sum(volumen_kg), 0) / 10 from mis) as altitud,
             (select coalesce(max(c), 0) from (select count(*) c from islas group by grupo) x) as mejor_racha,
             (select ok from dentro) or exists (
                 select 1 from mis a where a.kg_max is not null and a.kg_max > (
                     select max(b.kg_max) from mis b where b.id_ejercicio = a.id_ejercicio
                       and (b.fecha, coalesce(b.hora_inicio, time '00:00'), b.id_sesion)
                         < (a.fecha, coalesce(a.hora_inicio, time '00:00'), a.id_sesion))) as supero_marca)
  select v.codigo from datos, lateral (values
      ('primera_serie',       n_bloques >= 1),
      ('primer_record',       supero_marca),
      ('racha_3',             mejor_racha >= 3),
      ('racha_7',             mejor_racha >= 7),
      ('sesiones_10',         n_sesiones >= 10),
      ('altitud_500',         altitud >= 500),
      ('altitud_2000',        altitud >= 2000),
      ('primer_objetivo',     exists (select 1 from objetivo where id_usuario = u)),
      ('primera_publicacion', exists (select 1 from publicacion where id_usuario = u)),
      ('primera_quedada',     exists (select 1 from participacion where id_usuario = u and estado <> 'cancelado')),
      ('primer_plan',         exists (select 1 from evaluacion where id_usuario = u))
  ) as v(codigo, cumplido)
  where v.cumplido
$$;
revoke all on function interno.logros_cumplidos(uuid) from public, anon, authenticated;
