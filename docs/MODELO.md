# Modelo de datos: del diagrama E-R a las tablas

| Bloque | Entidad / relación del diagrama | Tabla | Notas |
|---|---|---|---|
| — | USUARIO | `usuario` | `id_usuario` = UUID de Supabase Auth |
| 1 Calendario | OBJETIVO (FIJA 1:n) | `objetivo` | `progreso` en %, NULL = sin medir |
| | EVENTO (AGENDA 1:n) | `evento` | tipo: entreno / evento / meta; `id_sesion` enlaza la sesión registrada al marcarlo hecho |
| | *SERIE PLANIFICADA* (ampliación, evento 1:n) | `evento_serie` | series previstas de un entreno; al pulsar Hecho se copian a una sesión real |
| 2 Entrenamiento | SESIÓN (REALIZA 1:n) | `sesion` | única por usuario+fecha+hora+nombre (evita duplicados al importar) |
| | SERIE (CONTIENE 1:n, SE USA EN n:1) | `serie` | única por sesión+ejercicio+nº de serie |
| | EJERCICIO | `ejercicio` | catálogo, solo admin |
| | LOGRO / CONSIGUE (m:n) | `logro`, `usuario_logro` | `logro.codigo` (ampliación) permite concederlos solos con `interno.comprobar_logros()`; sin código los asigna un admin |
| | SIGUE (m:n reflexiva) | `seguimiento` | no puedes seguirte a ti mismo |
| 3 Social | PUBLICACIÓN (PUBLICA 1:n) | `publicacion` | texto o foto obligatorio |
| | COMPARTE (sesión 1:n publicación) | `publicacion_sesion` | solo tus propias sesiones |
| | ME GUSTA (m:n) | `me_gusta` | |
| | QUEDADA (ORGANIZA 1:n, SE CELEBRA EN n:1) | `quedada` | |
| | PARTICIPA (m:n + Estado) | `participacion` | la base impide superar las plazas |
| | GIMNASIO | `gimnasio` | catálogo, solo admin |
| 4 Tracking IA | EVALUACIÓN (COMPLETA 1:n) | `evaluacion` | |
| | PLAN NUTRICIONAL (GENERA 1:n) | `plan_nutricional` | se calcula al guardar la evaluación (Mifflin-St Jeor), sin IA |
| | SUSCRIPCIÓN (CONTRATA 1:n) | `suscripcion` | la crea/actualiza la función `stripe-webhook` al pagar o cancelar; enlazada por `stripe_subscription_id` |
| | ANÁLISIS CORPORAL (SOLICITA 1:n) | `analisis_corporal` | solo Pro (política restrictiva), máx. 20/mes; IA Claude Sonnet 5.5; fotos reducidas en bucket privado |
| | COMIDA (REGISTRA 1:n) | `comida` | |

## Ambigüedades detectadas y cómo se han resuelto
1. **Récord (sí/no)** depende de las demás series: se calcula para que no quede desfasado.
2. **Progreso** de un objetivo no está ligado a ningún ejercicio ni medida: no se puede
   calcular solo; se guarda a mano.
3. **Condición** de un logro es texto libre: se mantiene como descripción legible y se añade `codigo`
   para los 11 logros automáticos (07/12/2026).
4. **COMPARTE** es 1:n pero el diagrama le da tabla propia: se mantiene, con una sesión
   por publicación como máximo.
5. **Plazas** de una quedada frente a **Estado** de participación: las canceladas no cuentan.
6. **EVENTO tipo "entreno"** y **SESIÓN**: el diagrama no los enlazaba. Ampliación acordada con el usuario
   (07/12/2026): un entreno puede llevar series planificadas, y al marcarlo hecho se registra solo como
   sesión (`evento.id_sesion`). No se registra nada si no hay plan (no se inventan series) ni antes de su fecha.
7. **Email** está también en la cuenta de Supabase Auth; se copia al crear el perfil.
8. Valores de nivel de experiencia, dificultad, actividad y estados: listas cerradas
   propuestas (ver `db/schema.sql`), fáciles de ampliar con una migración.

## Privacidad en el bloque social (07/12/2026)
- Cada usuario lee solo su propia fila de `usuario`. De los demás solo se ve **nombre y nivel**
  (función `interno.perfiles_publicos()`); nunca email ni fecha de nacimiento.
- Las fotos de perfil siguen siendo privadas. Las fotos de **publicaciones** las ven los usuarios con
  sesión mientras la publicación exista.
- Una sesión **compartida** en una publicación (COMPARTE) se puede ver (no modificar) por los demás.
- Las publicaciones las ven todos los usuarios con sesión (la app es por invitación); el muro muestra
  las tuyas y las de quien sigues.
- Al crear una quedada, el organizador queda apuntado y ocupa una de las plazas.

## Ideas tomadas del prototipo (07/12/2026)
- **Montaña**: altitud = volumen total (reps × kg) / 10 m; nivel cada 500 m (Valle, Bosque, Ladera,
  Cresta, Cima); racha = días seguidos con series hasta hoy o ayer. Se calcula, no se guarda.
- **Entreno rápido**: cada serie se añade a la sesión «Entreno de hoy» del día (se crea sola y se borra
  si se queda vacía).
- No incluido: «Entrenando ahora» y gimnasios por ubicación (fuera del modelo; necesitarían ubicación
  y estado en vivo). Análisis corporal con IA: pendiente de un servicio de pago.

## Resumen automático de sesiones (08/12/2026, decisión del usuario)
- Cada noche (pg_cron, 03:30 UTC) las sesiones de **más de 3 meses** se resumen: se conserva la sesión
  (fecha, hora, nombre, duración, notas) y, en `sesion_ejercicio_resumen`, por cada ejercicio el **peso
  máximo** y los **kg movidos**. Se borran sus series (repeticiones, nº de serie, RPE) y las series
  planificadas de eventos de más de 3 meses.
- `v_ejercicio_sesion` une detalle y resumen: montaña, progreso, récords y logros dan los mismos valores.
- Antes de resumir se conceden los logros ya cumplidos, para que nadie los pierda.
