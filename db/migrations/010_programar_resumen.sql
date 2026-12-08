-- Programa el resumen diario (solo en Supabase; requiere la extensión pg_cron).
create extension if not exists pg_cron;
-- Cada día a las 03:30 UTC (04:30 en España en invierno): resumir sesiones de más de 3 meses
select cron.schedule('resumir-sesiones-antiguas', '30 3 * * *', $$select interno.resumir_sesiones_antiguas(3)$$);
