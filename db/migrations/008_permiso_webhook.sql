-- La función stripe-webhook usa el rol service_role, que en este proyecto no tenía
-- permisos de lectura/escritura sobre las tablas. Se le da solo lo imprescindible.
grant select, insert, update on public.suscripcion to service_role;
