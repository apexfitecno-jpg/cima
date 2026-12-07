-- Logros automáticos. LOGRO.condicion sigue siendo el texto legible; se añade `codigo` para que
-- la base sepa comprobarlo. Los logros sin código los sigue asignando un administrador a mano.
-- Solo añade: no borra ni cambia datos existentes.

alter table public.logro add column codigo text unique;

insert into public.logro (codigo, nombre, descripcion, condicion, icono) values
  ('primera_serie',       'Primer paso',        'Tu primera serie registrada.',            'Registrar 1 serie',                          '🥾'),
  ('primer_record',       'Superación',         'Superaste tu marca en un ejercicio.',     'Levantar más kg que tu máximo anterior',     '🏆'),
  ('racha_3',             'Constancia',         'Tres días seguidos entrenando.',          'Entrenar 3 días seguidos',                   '🔥'),
  ('racha_7',             'Semana de hierro',   'Siete días seguidos entrenando.',         'Entrenar 7 días seguidos',                   '⚡'),
  ('sesiones_10',         'Mochila llena',      'Diez sesiones completadas.',              'Completar 10 sesiones con series',           '🎒'),
  ('altitud_500',         'Primer campamento',  'Llegaste a 500 m de altitud.',            'Mover 5.000 kg en total',                    '⛺'),
  ('altitud_2000',        'Cima',               'Alcanzaste el nivel Cima: 2.000 m.',      'Mover 20.000 kg en total',                   '🏔️'),
  ('primer_objetivo',     'Rumbo fijado',       'Te pusiste tu primer objetivo.',          'Crear un objetivo en el calendario',         '🎯'),
  ('primera_publicacion', 'A la vista',         'Tu primera publicación en la comunidad.', 'Publicar en Comunidad',                      '📣'),
  ('primera_quedada',     'En cordada',         'Te apuntaste a entrenar en grupo.',       'Apuntarse a una quedada',                    '🤝'),
  ('primer_plan',         'Combustible',        'Completaste tu evaluación de salud.',     'Hacer la evaluación en Salud',               '🥗')
on conflict (nombre) do update set codigo = excluded.codigo, descripcion = excluded.descripcion,
    condicion = excluded.condicion, icono = excluded.icono;

-- Qué logros con código cumple un usuario (solo lectura; uso interno)
create or replace function interno.logros_cumplidos(u uuid) returns setof text
    language sql stable security definer set search_path = public
as $$
  with mis_series as (
      select s.id_serie, s.id_ejercicio, s.kg, s.repeticiones, se.fecha, se.id_sesion
      from serie s join sesion se using (id_sesion) where se.id_usuario = u),
  dias as (select distinct fecha from mis_series),
  islas as (select fecha - (row_number() over (order by fecha))::int as grupo from dias),
  datos as (
      select (select count(*) from mis_series) as n_series,
             (select count(distinct id_sesion) from mis_series) as n_sesiones,
             (select coalesce(sum(repeticiones * kg), 0) / 10 from mis_series) as altitud,
             (select coalesce(max(c), 0) from (select count(*) c from islas group by grupo) x) as mejor_racha,
             exists (select 1 from mis_series a where a.kg is not null and a.kg > (
                         select max(b.kg) from mis_series b where b.id_ejercicio = a.id_ejercicio
                         and (b.fecha, b.id_serie) < (a.fecha, a.id_serie))) as supero_marca)
  select v.codigo from datos, lateral (values
      ('primera_serie',       n_series >= 1),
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

-- Concede al usuario que llama los logros que ya cumple y devuelve los NUEVOS.
-- Nadie puede concederse un logro que no cumple ni concedérselo a otra persona.
create or replace function interno.comprobar_logros() returns table (nombre text, icono text)
    language sql volatile security definer set search_path = public
as $$
  with nuevos as (
      insert into usuario_logro (id_usuario, id_logro)
      select auth.uid(), l.id_logro from logro l
      where auth.uid() is not null and l.codigo in (select interno.logros_cumplidos(auth.uid()))
      on conflict do nothing
      returning id_logro)
  select l.nombre, l.icono from nuevos join logro l using (id_logro) order by l.id_logro
$$;
revoke all on function interno.comprobar_logros() from public, anon;
grant execute on function interno.comprobar_logros() to authenticated;

-- Concede ya los logros que cumplen los usuarios actuales con sus datos existentes
insert into public.usuario_logro (id_usuario, id_logro)
select u.id_usuario, l.id_logro from public.usuario u join public.logro l
  on l.codigo in (select interno.logros_cumplidos(u.id_usuario))
on conflict do nothing;
