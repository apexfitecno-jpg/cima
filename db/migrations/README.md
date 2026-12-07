# Migraciones aplicadas en Supabase (proyecto docaizryljmipfhxaear)

| Orden | Nombre | Contenido |
|---|---|---|
| 1 | esquema_inicial | `db/schema.sql` (versión inicial) |
| 2 | bucket_privado_y_catalogo | `db/storage.sql` + `db/seed/catalogo_ejercicios.sql` |
| 3 | funciones_internas_fuera_de_la_api | `002_funciones_internas.sql` |
| 4 | series_planificadas | `003_series_planificadas.sql` |

`db/schema.sql` refleja siempre el estado final (1 + 3 + 4) para crear una base nueva.
Cada cambio futuro: nuevo archivo `NNN_descripcion.sql` aquí + actualizar `schema.sql`.
