-- Logros automáticos con DATOS FICTICIOS. Base local desechable.
\set ON_ERROR_STOP on
\set QUIET on
insert into auth.users values ('00000000-0000-0000-0000-0000000000a1','prueba_ana@ejemplo.test'),
                              ('00000000-0000-0000-0000-0000000000b2','prueba_beto@ejemplo.test');
insert into public.usuario (id_usuario,nombre,email) values
  ('00000000-0000-0000-0000-0000000000a1','Prueba Ana','prueba_ana@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000b2','Prueba Beto','prueba_beto@ejemplo.test');
insert into public.ejercicio (nombre) values ('Sentadilla') on conflict do nothing;
create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin perform set_config('request.jwt.claim.sub', u, false);
      perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false); end $$;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
grant execute on all functions in schema pg_temp to authenticated;
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');

select pg_temp.ok((select count(*) from interno.comprobar_logros()) = 0, 'sin datos no hay logros');

-- 3 días seguidos (5, 6 y 7 dic), sentadilla 20 reps a 100 → 110 kg: 6.200 kg = 620 m
insert into sesion (id_usuario, fecha, nombre_objetivo) values
  ('00000000-0000-0000-0000-0000000000a1','2026-12-05','D1'),('00000000-0000-0000-0000-0000000000a1','2026-12-06','D2'),
  ('00000000-0000-0000-0000-0000000000a1','2026-12-07','D3');
insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg)
  select s.id_sesion, (select id_ejercicio from ejercicio where nombre='Sentadilla'), 1, 20, v.kg
  from sesion s join (values ('D1',100),('D2',100),('D3',110)) v(n,kg) on v.n = s.nombre_objetivo;

create temp table nuevos as select * from interno.comprobar_logros();
select pg_temp.ok((select string_agg(nombre, ', ' order by nombre) from nuevos) = '3 días seguidos, 5.000 kg movidos, Primer récord, Primera serie',
  'desbloquea Primera serie, Primer récord, 3 días seguidos y 5.000 kg movidos (' || (select string_agg(nombre, ', ') from nuevos) || ')');
select pg_temp.ok((select count(*) from interno.comprobar_logros()) = 0, 'volver a comprobar no repite logros');
select pg_temp.ok((select count(*) from usuario_logro where id_usuario = '00000000-0000-0000-0000-0000000000a1') = 4, 'Ana tiene 4 logros');

-- Igualar la marca (100 → 100) no es superarla: Beto no consigue «Primer récord»
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
insert into sesion (id_usuario, fecha, nombre_objetivo) values ('00000000-0000-0000-0000-0000000000b2','2026-12-01','B1'),
                                                               ('00000000-0000-0000-0000-0000000000b2','2026-12-03','B2');
insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg)
  select s.id_sesion, (select id_ejercicio from ejercicio where nombre='Sentadilla'), 1, 5, 100 from sesion s
  where s.id_usuario = '00000000-0000-0000-0000-0000000000b2';
select pg_temp.ok((select string_agg(nombre, ', ') from interno.comprobar_logros()) = 'Primera serie',
  'Beto: solo Primera serie (igualar marca no cuenta; días no seguidos no son racha)');

-- Nadie puede darse un logro a mano ni ver la función interna de cálculo
do $$ begin
  insert into usuario_logro (id_usuario, id_logro) select '00000000-0000-0000-0000-0000000000b2', id_logro from logro where codigo = 'altitud_2000';
  raise exception 'FALLO: Beto se dio un logro';
exception when insufficient_privilege then raise notice 'OK  nadie se concede logros a mano'; end $$;
do $$ begin
  perform interno.logros_cumplidos('00000000-0000-0000-0000-0000000000a1');
  raise exception 'FALLO: función interna accesible';
exception when insufficient_privilege then raise notice 'OK  la función de cálculo no es accesible para usuarios'; end $$;

-- Objetivo y evaluación
insert into objetivo (id_usuario, descripcion) values ('00000000-0000-0000-0000-0000000000b2','Sentadilla 120');
insert into evaluacion (id_usuario, peso_kg) values ('00000000-0000-0000-0000-0000000000b2', 80);
select pg_temp.ok((select string_agg(nombre, ', ' order by nombre) from interno.comprobar_logros()) = 'Evaluación de salud, Primer objetivo',
  'Beto: Primer objetivo y Evaluación de salud al crear objetivo y evaluación');
reset role;
\echo '=== PRUEBAS DE LOGROS SUPERADAS ==='
