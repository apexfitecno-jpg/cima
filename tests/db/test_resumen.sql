-- Resumen de sesiones antiguas con DATOS FICTICIOS. Base local desechable.
\set ON_ERROR_STOP on
\set QUIET on
insert into auth.users values ('00000000-0000-0000-0000-0000000000a1','prueba_ana@ejemplo.test'),
                              ('00000000-0000-0000-0000-0000000000b2','prueba_beto@ejemplo.test');
insert into public.usuario (id_usuario,nombre,email) values
  ('00000000-0000-0000-0000-0000000000a1','Prueba Ana','prueba_ana@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000b2','Prueba Beto','prueba_beto@ejemplo.test');
insert into public.ejercicio (nombre, grupo_muscular) values ('Sentadilla','Pierna'),('Press banca','Pecho') on conflict do nothing;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin perform set_config('request.jwt.claim.sub', u, false);
      perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false); end $$;
grant execute on all functions in schema pg_temp to authenticated;

-- Ana: sesión ANTIGUA (hace 5 meses) con 2 ejercicios y otra RECIENTE (hace 1 semana)
insert into sesion (id_usuario, fecha, nombre_objetivo) values
  ('00000000-0000-0000-0000-0000000000a1', current_date - 150, 'Antigua'),
  ('00000000-0000-0000-0000-0000000000a1', current_date - 7,   'Reciente');
insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg, rpe)
select s.id_sesion, e.id_ejercicio, v.n, v.r, v.kg, 8 from sesion s
join (values ('Antigua','Sentadilla',1,10,100),('Antigua','Sentadilla',2,8,110),('Antigua','Press banca',1,8,70),
             ('Reciente','Sentadilla',1,5,105)) v(ses, ej, n, r, kg) on v.ses = s.nombre_objetivo
join ejercicio e on e.nombre = v.ej;
-- evento antiguo con plan
insert into evento (id_usuario, titulo, tipo, fecha) values ('00000000-0000-0000-0000-0000000000a1','Plan viejo','entreno', current_date - 120);
insert into evento_serie (id_evento, id_ejercicio, numero_serie, repeticiones) select 1, id_ejercicio, 1, 5 from ejercicio where nombre='Sentadilla';

-- Antes: volumen total, récords y logros
create temp table antes as
  select (select sum(volumen_kg) from v_ejercicio_sesion where id_usuario = '00000000-0000-0000-0000-0000000000a1') as vol,
         (select count(*) filter (where es_record) from v_ejercicio_sesion) as rec,
         (select string_agg(c, ',' order by c) from interno.logros_cumplidos('00000000-0000-0000-0000-0000000000a1') c) as logros;

select pg_temp.ok(interno.resumir_sesiones_antiguas() = 1, 'se resume 1 sesión (la de hace 5 meses)');
select pg_temp.ok(interno.resumir_sesiones_antiguas() = 0, 'volver a ejecutarlo no hace nada');

select pg_temp.ok((select count(*) from serie s join sesion se using (id_sesion) where se.nombre_objetivo = 'Antigua') = 0,
  'series, repeticiones y RPE de la sesión antigua borradas');
select pg_temp.ok((select count(*) from serie s join sesion se using (id_sesion) where se.nombre_objetivo = 'Reciente') = 1,
  'la sesión reciente conserva todo el detalle');
select pg_temp.ok((select string_agg(e.nombre || ':' || r.kg_max || '/' || r.volumen_kg, ' ' order by e.nombre)
                   from sesion_ejercicio_resumen r join ejercicio e using (id_ejercicio))
                  = 'Press banca:70.00/560.00 Sentadilla:110.00/1880.00',
  'resumen guardado: peso máximo y kg movidos por ejercicio');
select pg_temp.ok((select fecha = current_date - 150 and resumida_en is not null from sesion where nombre_objetivo = 'Antigua'),
  'la sesión antigua sigue existiendo (fecha y nombre) marcada como resumida');
select pg_temp.ok((select sum(volumen_kg) from v_ejercicio_sesion where id_usuario = '00000000-0000-0000-0000-0000000000a1') = (select vol from antes),
  'la altitud (kg movidos) no cambia al resumir');
select pg_temp.ok((select string_agg(l.codigo, ',' order by l.codigo) from usuario_logro ul join logro l using (id_logro)
                   where ul.id_usuario = '00000000-0000-0000-0000-0000000000a1') = (select logros from antes),
  'al resumir se conceden antes los logros ya cumplidos (incluida «Superación»)');
select pg_temp.ok((select count(*) from evento_serie) = 0, 'series planificadas de eventos antiguos borradas');

-- Récords: 105 kg reciente NO es récord (el máximo resumido fue 110)
insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg)
select id_sesion, (select id_ejercicio from ejercicio where nombre='Sentadilla'), 2, 3, 115 from sesion where nombre_objetivo = 'Reciente';
select pg_temp.ok((select string_agg(kg::text || '=' || es_record, ' ' order by numero_serie) from v_serie) = '105.00=false 115.00=true',
  'récords: 105 no supera el 110 resumido; 115 sí');

-- Permisos: Beto no ve el resumen de Ana ni puede escribir en él
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
select pg_temp.ok((select count(*) from sesion_ejercicio_resumen) = 0, 'Beto no ve el resumen de Ana');
do $$ begin
  insert into sesion_ejercicio_resumen values (1, 1, 999, 0);
  raise exception 'FALLO: Beto escribió un resumen';
exception when insufficient_privilege then raise notice 'OK  nadie escribe resúmenes a mano'; end $$;
do $$ begin
  perform interno.resumir_sesiones_antiguas();
  raise exception 'FALLO: un usuario ejecutó el resumen';
exception when insufficient_privilege then raise notice 'OK  solo el servidor ejecuta el resumen'; end $$;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok((select count(*) from v_ejercicio_sesion where resumida) = 2, 'Ana ve su sesión resumida en la vista');
reset role;
\echo '=== PRUEBAS DE RESUMEN SUPERADAS ==='
