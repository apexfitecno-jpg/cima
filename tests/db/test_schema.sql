-- Pruebas de la base de datos con DATOS FICTICIOS (usuarios "prueba_*").
-- Se ejecutan sobre una base local desechable: ver tests/db/run.sh
\set ON_ERROR_STOP on
\set QUIET on

-- ---------- Datos ficticios (como superusuario) ----------
insert into auth.users values
  ('00000000-0000-0000-0000-00000000000a','prueba_ana@ejemplo.test'),
  ('00000000-0000-0000-0000-00000000000b','prueba_beto@ejemplo.test'),
  ('00000000-0000-0000-0000-00000000000c','prueba_admin@ejemplo.test');
insert into public.app_admin values ('00000000-0000-0000-0000-00000000000c');

create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', u, false);
  perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false);
end $$;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
grant execute on all functions in schema pg_temp to authenticated;

-- ---------- 1. Cada usuario crea su perfil ----------
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-00000000000a');
insert into usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-00000000000a','Prueba Ana','prueba_ana@ejemplo.test');
select pg_temp.como('00000000-0000-0000-0000-00000000000b');
insert into usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-00000000000b','Prueba Beto','prueba_beto@ejemplo.test');
select pg_temp.como('00000000-0000-0000-0000-00000000000c');
insert into usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-00000000000c','Prueba Admin','prueba_admin@ejemplo.test');

-- No se puede crear el perfil de otra persona
do $$ begin
  insert into usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-00000000000a','Falso','x@ejemplo.test');
  raise exception 'FALLO: perfil ajeno creado';
exception when insufficient_privilege or unique_violation then raise notice 'OK  no se crea perfil ajeno'; end $$;

-- ---------- 2. Catálogo: solo admin escribe ----------
select pg_temp.como('00000000-0000-0000-0000-00000000000a');
do $$ begin
  insert into ejercicio (nombre) values ('Ejercicio pirata');
  raise exception 'FALLO: usuario normal modificó el catálogo';
exception when insufficient_privilege then raise notice 'OK  usuario normal no escribe en catálogo'; end $$;
do $$ begin
  insert into app_admin values ('00000000-0000-0000-0000-00000000000a');
  raise exception 'FALLO: usuario se hizo admin';
exception when insufficient_privilege then raise notice 'OK  nadie se hace admin a sí mismo'; end $$;

select pg_temp.como('00000000-0000-0000-0000-00000000000c');
\i db/seed/catalogo_ejercicios.sql
\i db/seed/catalogo_ejercicios.sql
select pg_temp.ok((select count(*) from ejercicio) = 41, 'catálogo (41 ejercicios) cargado 2 veces sin duplicar');

-- ---------- 3. Sesiones y series de Ana ----------
select pg_temp.como('00000000-0000-0000-0000-00000000000a');
insert into sesion (id_usuario,fecha,hora_inicio,duracion_min,nombre_objetivo)
values ('00000000-0000-0000-0000-00000000000a','2026-11-02','18:00',60,'Pecho'),
       ('00000000-0000-0000-0000-00000000000a','2026-11-09','18:00',55,'Pecho');
insert into serie (id_sesion,id_ejercicio,numero_serie,repeticiones,kg,rpe)
select s.id_sesion, e.id_ejercicio, n, 8, k, 8
from (values ('2026-11-02'::date,1,60.0),('2026-11-02',2,62.5),('2026-11-09',1,62.5),('2026-11-09',2,65.0)) v(f,n,k)
join sesion s on s.fecha = v.f join ejercicio e on e.nombre = 'Press banca';

select pg_temp.ok((select count(*) from v_serie where es_record) = 3,
  'récords calculados: 60 → 62,5 → (62,5 empate no cuenta) → 65');
select pg_temp.ok((select kg from v_serie where es_record order by fecha desc, numero_serie desc limit 1) = 65,
  'último récord = 65 kg');

-- Reimportar la misma sesión no la duplica
insert into sesion (id_usuario,fecha,hora_inicio,duracion_min,nombre_objetivo)
values ('00000000-0000-0000-0000-00000000000a','2026-11-02','18:00',60,'Pecho')
on conflict on constraint sesion_unica do nothing;
select pg_temp.ok((select count(*) from sesion) = 2, 'sesión reimportada no se duplica');

-- Datos imposibles se rechazan
do $$ begin
  insert into serie (id_sesion,id_ejercicio,numero_serie,repeticiones,kg)
  select min(id_sesion), 1, 9, 5, -10 from sesion;
  raise exception 'FALLO: kg negativo aceptado';
exception when check_violation then raise notice 'OK  kg negativo rechazado'; end $$;

-- Transacción: si una serie falla, no queda la sesión a medias
do $$ declare sid bigint; begin
  begin
    insert into sesion (id_usuario,fecha) values ('00000000-0000-0000-0000-00000000000a','2026-11-16') returning id_sesion into sid;
    insert into serie (id_sesion,id_ejercicio,numero_serie,repeticiones,rpe) values (sid,1,1,8,15);
  exception when check_violation then null; end;
end $$;
select pg_temp.ok(not exists (select 1 from sesion where fecha='2026-11-16'), 'guardado parcial revertido');

-- ---------- 4. Privacidad entre usuarios ----------
select pg_temp.como('00000000-0000-0000-0000-00000000000b');
select pg_temp.ok((select count(*) from sesion) = 0, 'Beto no ve las sesiones de Ana');
select pg_temp.ok((select count(*) from v_serie) = 0, 'Beto no ve las series de Ana (vista)');
update sesion set notas = 'hackeado';
delete from serie;
select pg_temp.como('00000000-0000-0000-0000-00000000000a');
select pg_temp.ok((select count(*) from serie) = 4 and not exists (select 1 from sesion where notas='hackeado'),
  'Beto no puede modificar ni borrar datos de Ana');

-- ---------- 5. Social: seguir, publicar, quedadas con plazas ----------
insert into seguimiento values ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000000b');
do $$ begin
  insert into seguimiento values ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000000a');
  raise exception 'FALLO: seguirse a sí mismo';
exception when check_violation then raise notice 'OK  no puedes seguirte a ti mismo'; end $$;

select pg_temp.como('00000000-0000-0000-0000-00000000000c');
insert into gimnasio (nombre,direccion) values ('Gimnasio FICTICIO de prueba','Calle Inventada 1');
select pg_temp.como('00000000-0000-0000-0000-00000000000a');
insert into quedada (id_usuario,id_gimnasio,fecha,hora,plazas)
select '00000000-0000-0000-0000-00000000000a', id_gimnasio, '2026-12-20','10:00',1 from gimnasio;
insert into participacion (id_usuario,id_quedada) select '00000000-0000-0000-0000-00000000000a', id_quedada from quedada;
select pg_temp.como('00000000-0000-0000-0000-00000000000b');
do $$ begin
  insert into participacion (id_usuario,id_quedada) select '00000000-0000-0000-0000-00000000000b', id_quedada from quedada;
  raise exception 'FALLO: se superaron las plazas';
exception when check_violation then raise notice 'OK  no se superan las plazas de una quedada'; end $$;

-- Beto no puede compartir una sesión que no es suya
insert into publicacion (id_usuario,texto) values ('00000000-0000-0000-0000-00000000000b','Hola');
do $$ begin
  insert into publicacion_sesion select p.id_publicacion, 1 from publicacion p;
  raise exception 'FALLO: compartió sesión ajena';
exception when insufficient_privilege or foreign_key_violation then raise notice 'OK  no se comparte una sesión ajena'; end $$;

-- ---------- 6. Pro: suscripción solo la da un admin ----------
do $$ begin
  insert into suscripcion (id_usuario,fecha_inicio) values ('00000000-0000-0000-0000-00000000000b',current_date);
  raise exception 'FALLO: usuario se regaló el plan Pro';
exception when insufficient_privilege then raise notice 'OK  nadie se activa Pro a sí mismo'; end $$;

-- ---------- 7. Visitante sin sesión ----------
reset role;
set role anon;
do $$ begin
  perform 1 from usuario;
  raise exception 'FALLO: anónimo lee usuarios';
exception when insufficient_privilege then raise notice 'OK  sin sesión no se lee nada'; end $$;
reset role;

\echo '=== TODAS LAS PRUEBAS SUPERADAS ==='
