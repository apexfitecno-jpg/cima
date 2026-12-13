# Migraciones aplicadas en Supabase (proyecto docaizryljmipfhxaear)

| Orden | Nombre | Contenido |
|---|---|---|
| 1 | esquema_inicial | `db/schema.sql` (versión inicial) |
| 2 | bucket_privado_y_catalogo | `db/storage.sql` + `db/seed/catalogo_ejercicios.sql` |
| 3 | funciones_internas_fuera_de_la_api | `002_funciones_internas.sql` |
| 4 | series_planificadas | `003_series_planificadas.sql` |
| 5 | social | `004_social.sql` (la parte de Storage está también en `db/storage.sql`) |
| 6 | salud_y_catalogo | `005_salud_y_catalogo.sql` (el catálogo final está también en `db/seed/`) |
| 7 | logros | `006_logros.sql` |
| 8 | pro_stripe | `007_pro_stripe.sql` |
| 9 | permiso_webhook_suscripcion | `008_permiso_webhook.sql` |
| 10 | resumen_sesiones | `009_resumen_sesiones.sql` |
| 11 | programar_resumen_diario | `010_programar_resumen.sql` (pg_cron, solo en Supabase) |
| 12 | plan_entreno | `011_plan_entreno.sql` (objetivos, plan, evaluación y ejercicios de potencia) |
| 13 | logros_sin_montana | `012_logros_sin_montana.sql` (solo textos del catálogo de logros) |

`db/schema.sql` refleja siempre el estado final (la tarea de pg_cron se crea aparte con 010) (1 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 12 + 13) para crear una base nueva.
Cada cambio futuro: nuevo archivo `NNN_descripcion.sql` aquí + actualizar `schema.sql`.

Función de Supabase `stripe-webhook`: código en `supabase/functions/stripe-webhook/index.ts` (desplegada sin verificación JWT; la seguridad es la firma de Stripe).
