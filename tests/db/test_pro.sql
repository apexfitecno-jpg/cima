-- Modo Pro con DATOS FICTICIOS. Base local desechable.
\set ON_ERROR_STOP on
\set QUIET on
insert into auth.users values ('00000000-0000-0000-0000-0000000000a1','prueba_ana@ejemplo.test');
insert into public.usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-0000000000a1','Prueba Ana','prueba_ana@ejemplo.test');
create or replace function pg_temp.como(u text) returns void language plpgsql as $$
begin perform set_config('request.jwt.claim.sub', u, false);
      perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, false); end $$;
create or replace function pg_temp.ok(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'FALLO: %', msg; end if; raise notice 'OK  %', msg; end $$;
grant execute on all functions in schema pg_temp to authenticated;

set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok(not interno.es_pro(auth.uid()), 'sin pagar no eres Pro');
do $$ begin
  insert into analisis_corporal (id_usuario, comentario_ia) values ('00000000-0000-0000-0000-0000000000a1','x');
  raise exception 'FALLO: análisis sin Pro';
exception when insufficient_privilege then raise notice 'OK  sin Pro no se puede guardar un análisis'; end $$;
do $$ begin
  insert into suscripcion (id_usuario, fecha_inicio, estado) values ('00000000-0000-0000-0000-0000000000a1', current_date, 'activa');
  raise exception 'FALLO: se activó Pro a sí misma';
exception when insufficient_privilege then raise notice 'OK  nadie se activa Pro sin pagar'; end $$;
reset role;

-- Lo que hace la función stripe-webhook (con permisos de servidor) al completarse el pago
insert into suscripcion (id_usuario, plan, fecha_inicio, fecha_fin, precio, estado, stripe_customer_id, stripe_subscription_id)
values ('00000000-0000-0000-0000-0000000000a1','pro', current_date, current_date + 30, 9.99, 'activa', 'cus_PRUEBA', 'sub_PRUEBA')
on conflict (stripe_subscription_id) do update set estado = excluded.estado, fecha_fin = excluded.fecha_fin;
-- El mismo aviso repetido no duplica
insert into suscripcion (id_usuario, plan, fecha_inicio, fecha_fin, precio, estado, stripe_customer_id, stripe_subscription_id)
values ('00000000-0000-0000-0000-0000000000a1','pro', current_date, current_date + 30, 9.99, 'activa', 'cus_PRUEBA', 'sub_PRUEBA')
on conflict (stripe_subscription_id) do update set estado = excluded.estado, fecha_fin = excluded.fecha_fin;
select pg_temp.ok((select count(*) from suscripcion) = 1, 'aviso de Stripe repetido: una sola suscripción');

set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok(interno.es_pro(auth.uid()), 'tras pagar eres Pro');
insert into analisis_corporal (id_usuario, fecha, grasa_estimada_pct, comentario_ia)
  select '00000000-0000-0000-0000-0000000000a1', current_date, 18, 'prueba' from generate_series(1, 20);
select pg_temp.ok((select count(*) from analisis_corporal) = 20, 'Pro guarda análisis (20 este mes)');
do $$ begin
  insert into analisis_corporal (id_usuario, fecha, comentario_ia) values ('00000000-0000-0000-0000-0000000000a1', current_date, 'x');
  raise exception 'FALLO: superó el tope';
exception when check_violation then raise notice 'OK  el análisis 21 del mes se rechaza (tope de gasto)'; end $$;
reset role;

-- Cancelación al final del periodo (customer.subscription.deleted)
update suscripcion set estado = 'cancelada', fecha_fin = current_date where stripe_subscription_id = 'sub_PRUEBA';
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok(not interno.es_pro(auth.uid()), 'al cancelar deja de ser Pro');
select pg_temp.ok((select count(*) from analisis_corporal) = 20, 'pero conserva sus análisis anteriores');
reset role;
-- Borrar análisis: cada uno solo los suyos (misma sentencia que consultas.borrar_analisis)
insert into auth.users values ('00000000-0000-0000-0000-0000000000b2','prueba_beto@ejemplo.test');
insert into public.usuario (id_usuario,nombre,email) values ('00000000-0000-0000-0000-0000000000b2','Prueba Beto','prueba_beto@ejemplo.test');
set role authenticated;
select pg_temp.como('00000000-0000-0000-0000-0000000000b2');
delete from analisis_corporal where id_analisis = (select min(id_analisis) from analisis_corporal)
  and id_usuario = '00000000-0000-0000-0000-0000000000b2';
delete from analisis_corporal;
select pg_temp.como('00000000-0000-0000-0000-0000000000a1');
select pg_temp.ok((select count(*) from analisis_corporal) = 20, 'Beto no puede borrar los análisis de Ana');
delete from analisis_corporal where id_analisis = (select min(id_analisis) from analisis_corporal)
  and id_usuario = '00000000-0000-0000-0000-0000000000a1';
select pg_temp.ok((select count(*) from analisis_corporal) = 19, 'Ana borra su propio análisis');
reset role;
\echo '=== PRUEBAS PRO SUPERADAS ==='
