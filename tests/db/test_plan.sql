-- Plan de entrenamiento y su evaluación con DATOS FICTICIOS. Base local desechable.
\set ON_ERROR_STOP on
\set QUIET on
insert into auth.users values ('00000000-0000-0000-0000-0000000000a1','prueba_ana@ejemplo.test'),
                              ('00000000-0000-0000-0000-0000000000b2','prueba_beto@ejemplo.test');
insert into public.usuario (id_usuario,nombre,email) values
  ('00000000-0000-0000-0000-0000000000a1','Prueba Ana','prueba_ana@ejemplo.test'),
  ('00000000-0000-0000-0000-0000000000b2','Prueba Beto','prueba_beto@ejemplo.test');
create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin perform set_config('request.jwt.claim.sub', u, false);
      perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false); end $$;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
grant execute on all functions in schema pg_temp to authenticated;

select pg_temp.ok((select count(*) from ejercicio where nombre in ('Salto con contramovimiento','Sprint',
  'Cargada de potencia','Lanzamiento de balón medicinal','Flexiones','Sentadilla goblet')) = 6,
  'el catálogo tiene los ejercicios de potencia y resistencia');

set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
insert into plan_entreno (id_usuario, objetivo, dias_semana, fecha_inicio)
  values ('00000000-0000-0000-0000-0000000000a1', 'hipertrofia', '{0,2,4}', current_date);
select pg_temp.ok((select count(*) from plan_entreno) = 1, 'Ana empieza un plan de hipertrofia');
do $$ begin
  insert into plan_entreno (id_usuario, objetivo, dias_semana, fecha_inicio)
    values ('00000000-0000-0000-0000-0000000000a1', 'resistencia', '{1,3}', current_date);
  raise exception 'FALLO: dos planes activos';
exception when unique_violation then raise notice 'OK  solo puede haber un plan activo por persona'; end $$;
do $$ begin
  insert into plan_entreno (id_usuario, objetivo, dias_semana, fecha_inicio)
    values ('00000000-0000-0000-0000-0000000000a1', 'fuerza_bruta', '{1,3}', current_date);
  raise exception 'FALLO: objetivo inventado';
exception when check_violation then raise notice 'OK  solo hipertrofia, resistencia o explosividad'; end $$;
do $$ begin
  update plan_entreno set dias_semana = '{0}' where activo;
  raise exception 'FALLO: 1 día';
exception when check_violation then raise notice 'OK  entre 2 y 4 días por semana'; end $$;
do $$ begin
  update plan_entreno set dias_semana = '{0,9}' where activo;
  raise exception 'FALLO: día 9';
exception when check_violation then raise notice 'OK  los días van de lunes (0) a domingo (6)'; end $$;

insert into evento (id_usuario, titulo, tipo, fecha, id_plan)
  select '00000000-0000-0000-0000-0000000000a1', 'Hipertrofia · A', 'entreno', current_date, id_plan from plan_entreno;
insert into evaluacion_plan (id_plan, fecha, tests, comodidad, fatiga)
  select id_plan, current_date, '{"perimetro_brazo": 35.5}', 4, 2 from plan_entreno;
select pg_temp.ok((select (tests->>'perimetro_brazo')::numeric from evaluacion_plan) = 35.5, 'Ana guarda una evaluación');
do $$ begin
  insert into evaluacion_plan (id_plan, fecha, tests) select id_plan, current_date, '[]' from plan_entreno;
  raise exception 'FALLO: tests no objeto';
exception when check_violation or unique_violation then raise notice 'OK  los tests son un objeto y hay una evaluación por día'; end $$;
do $$ begin
  update evaluacion_plan set comodidad = 7;
  raise exception 'FALLO: comodidad 7';
exception when check_violation then raise notice 'OK  las sensaciones van de 1 a 5'; end $$;

-- Beto no ve ni toca nada de Ana
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
select pg_temp.ok((select count(*) from plan_entreno) = 0 and (select count(*) from evaluacion_plan) = 0,
                  'Beto no ve el plan ni las evaluaciones de Ana');
reset role;
create temp table ids as select id_plan from plan_entreno;
grant select on ids to authenticated;
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
do $$ begin
  insert into evaluacion_plan (id_plan, fecha, comodidad) select id_plan, current_date + 1, 5 from ids;
  raise exception 'FALLO: Beto evalúa el plan de Ana';
exception when insufficient_privilege then raise notice 'OK  Beto no puede evaluar el plan de Ana'; end $$;
do $$ begin
  insert into evento (id_usuario, titulo, tipo, fecha, id_plan)
    select '00000000-0000-0000-0000-0000000000b2', 'x', 'entreno', current_date, id_plan from ids;
  raise exception 'FALLO: Beto enlaza su evento al plan de Ana';
exception when insufficient_privilege then raise notice 'OK  nadie enlaza un evento a un plan ajeno'; end $$;
update plan_entreno set activo = false;   -- no afecta a nada que no sea suyo
reset role;
select pg_temp.ok((select activo from plan_entreno), 'Beto no puede cerrar el plan de Ana');

-- Ana termina el plan y empieza otro; borrar el plan borra sus evaluaciones y desenlaza los eventos
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
update plan_entreno set activo = false, fecha_fin = current_date;
insert into plan_entreno (id_usuario, objetivo, dias_semana, fecha_inicio)
  values ('00000000-0000-0000-0000-0000000000a1', 'explosividad', '{1,4}', current_date);
select pg_temp.ok((select count(*) from plan_entreno where activo) = 1 and (select count(*) from plan_entreno) = 2,
                  'tras terminar un plan se puede empezar otro');
delete from plan_entreno where not activo;
select pg_temp.ok((select count(*) from evaluacion_plan) = 0, 'al borrar un plan se borran sus evaluaciones');
select pg_temp.ok((select count(*) from evento where id_plan is null) = 1, 'el entreno se conserva, sin plan');
reset role;
