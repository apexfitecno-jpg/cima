-- Pruebas del bloque social con DATOS FICTICIOS (usuarios prueba_*). Base local desechable.
\set ON_ERROR_STOP on
\set QUIET on

insert into auth.users values
  ('00000000-0000-0000-0000-0000000000a1','prueba_ana@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000b2','prueba_beto@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000c3','prueba_cris@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000d4','prueba_admin@ejemplo.test');
insert into public.app_admin values ('00000000-0000-0000-0000-0000000000d4');
insert into public.usuario (id_usuario,nombre,email,fecha_nacimiento) values
  ('00000000-0000-0000-0000-0000000000a1','Prueba Ana','prueba_ana@ejemplo.test','1990-01-01'),
  ('00000000-0000-0000-0000-0000000000b2','Prueba Beto','prueba_beto@ejemplo.test',null),
  ('00000000-0000-0000-0000-0000000000c3','Prueba Cris','prueba_cris@ejemplo.test',null),
  ('00000000-0000-0000-0000-0000000000d4','Prueba Admin','prueba_admin@ejemplo.test',null);
insert into public.ejercicio (nombre) values ('Sentadilla');
-- Beto: una sesión que compartirá y otra privada
insert into public.sesion (id_usuario,fecha,nombre_objetivo) values
  ('00000000-0000-0000-0000-0000000000b2','2026-12-05','Compartida'),
  ('00000000-0000-0000-0000-0000000000b2','2026-12-06','Privada');
insert into public.serie (id_sesion,id_ejercicio,numero_serie,repeticiones,kg) values (1,1,1,5,100),(2,1,1,5,120);
insert into storage.objects (bucket_id,name) values
  ('privado','00000000-0000-0000-0000-0000000000b2/publicaciones/x.jpg'),
  ('privado','00000000-0000-0000-0000-0000000000b2/perfil/foto.jpg');

create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', u, false);
  perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false);
end $$;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
grant execute on all functions in schema pg_temp to authenticated;
set role authenticated;

-- ---------- Privacidad de perfiles
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok((select count(*) from usuario) = 1, 'Ana solo lee su propia fila (no emails ni fechas ajenas)');
select pg_temp.ok((select count(*) from interno.perfiles_publicos()) = 4, 'perfiles públicos: se ven los nombres de todos');
select pg_temp.ok(not exists (select 1 from information_schema.columns where table_schema='interno'
                  and column_name = 'email'), 'el perfil público no expone el email');

-- ---------- Seguir
insert into seguimiento values ('00000000-0000-0000-0000-0000000000a1','00000000-0000-0000-0000-0000000000b2');
do $$ begin
  insert into seguimiento values ('00000000-0000-0000-0000-0000000000c3','00000000-0000-0000-0000-0000000000b2');
  raise exception 'FALLO: Ana hizo que Cris siguiera a alguien';
exception when insufficient_privilege then raise notice 'OK  nadie puede seguir en nombre de otro'; end $$;

-- ---------- Beto publica compartiendo su sesión y con foto
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
insert into publicacion (id_usuario,texto,foto) values ('00000000-0000-0000-0000-0000000000b2','¡Nueva marca!',
  '00000000-0000-0000-0000-0000000000b2/publicaciones/x.jpg');
insert into publicacion_sesion values (1, 1);

select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok((select count(*) from sesion) = 1, 'Ana ve la sesión compartida de Beto, no la privada');
select pg_temp.ok((select count(*) from serie) = 1 and (select kg from serie) = 100, 'Ana ve solo las series de la sesión compartida');
select pg_temp.ok((select count(*) from sesion where id_usuario = '00000000-0000-0000-0000-0000000000a1') = 0,
  'el historial de Ana (filtrado por su usuario) no mezcla sesiones ajenas');
update sesion set notas = 'hack';
delete from serie;
select pg_temp.ok((select count(*) from storage.objects where name like '%publicaciones%') = 1,
  'Ana ve la foto de la publicación de Beto');
select pg_temp.ok((select count(*) from storage.objects where name like '%perfil%') = 0,
  'Ana NO ve la foto de perfil de Beto');

-- Ana no puede compartir una sesión de Beto en su publicación
insert into publicacion (id_usuario,texto) values ('00000000-0000-0000-0000-0000000000a1','Hola');
do $$ begin
  insert into publicacion_sesion values (2, 2);
  raise exception 'FALLO: Ana compartió una sesión de Beto';
exception when insufficient_privilege then raise notice 'OK  no se puede compartir una sesión ajena'; end $$;

-- Me gusta
insert into me_gusta values ('00000000-0000-0000-0000-0000000000a1', 1);
insert into me_gusta values ('00000000-0000-0000-0000-0000000000a1', 1) on conflict do nothing;
select pg_temp.ok((select count(*) from me_gusta) = 1, 'me gusta: dos clics no cuentan doble');
do $$ begin
  insert into me_gusta values ('00000000-0000-0000-0000-0000000000c3', 1);
  raise exception 'FALLO: me gusta en nombre de otro';
exception when insufficient_privilege then raise notice 'OK  nadie da me gusta en nombre de otro'; end $$;

reset role;
select pg_temp.ok((select notas from sesion where id_sesion = 1) is null and (select count(*) from serie) = 2,
  'Ana no pudo modificar ni borrar la sesión compartida de Beto');
set role authenticated;

-- ---------- Gimnasios: solo admin
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
do $$ begin
  insert into gimnasio (nombre) values ('Gimnasio pirata');
  raise exception 'FALLO: usuario normal creó gimnasio';
exception when insufficient_privilege then raise notice 'OK  solo un administrador da de alta gimnasios'; end $$;
select pg_temp.como('00000000-0000-0000-0000-0000000000d4');
insert into gimnasio (nombre, direccion) values ('Gimnasio FICTICIO de prueba', 'Calle Inventada 1');

-- ---------- Quedada de 2 plazas: Ana organiza (ocupa 1), Beto entra, Cris no cabe
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
insert into quedada (id_usuario,id_gimnasio,fecha,hora,plazas) select '00000000-0000-0000-0000-0000000000a1', id_gimnasio, '2026-12-20', '10:00', 2 from gimnasio;
insert into participacion values ('00000000-0000-0000-0000-0000000000a1',1,'confirmado');
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
insert into participacion (id_usuario,id_quedada,estado) values ('00000000-0000-0000-0000-0000000000b2',1,'apuntado')
  on conflict (id_usuario,id_quedada) do update set estado = 'apuntado';
select pg_temp.como('00000000-0000-0000-0000-0000000000c3');
do $$ begin
  insert into participacion (id_usuario,id_quedada,estado) values ('00000000-0000-0000-0000-0000000000c3',1,'apuntado');
  raise exception 'FALLO: se superaron las plazas';
exception when check_violation then raise notice 'OK  quedada llena: no entra nadie más'; end $$;
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
update participacion set estado = 'cancelado' where id_usuario = '00000000-0000-0000-0000-0000000000b2' and id_quedada = 1;
select pg_temp.como('00000000-0000-0000-0000-0000000000c3');
insert into participacion (id_usuario,id_quedada,estado) values ('00000000-0000-0000-0000-0000000000c3',1,'apuntado');
select pg_temp.ok(true, 'al cancelar Beto, Cris ocupa la plaza libre');
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
delete from quedada where id_quedada = 1;
update participacion set estado = 'cancelado' where id_usuario = '00000000-0000-0000-0000-0000000000c3';
reset role;
select pg_temp.ok((select count(*) from quedada) = 1 and
  (select estado from participacion where id_usuario = '00000000-0000-0000-0000-0000000000c3') = 'apuntado',
  'Beto no puede borrar la quedada de Ana ni cancelar la plaza de Cris');

\echo '=== PRUEBAS SOCIALES SUPERADAS ==='
