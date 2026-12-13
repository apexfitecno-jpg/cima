# CIMA · Registro del proyecto

## Dónde está cada cambio
| Ámbito | Estado |
|---|---|
| Local (espacio de trabajo de Claude) | Estructura, esquema SQL, pruebas, configuración |
| GitHub | Publicado en apexfitecno-jpg/cima (rama main) |
| Supabase | Esquema, seguridad, bucket privado y catálogo aplicados (proyecto `docaizryljmipfhxaear`, eu-west-1) |
| Internet (Streamlit Cloud) | Activa en https://cima-entrenos.streamlit.app (se actualiza sola con cada push a main) |

## Completado
- [x] Análisis del modelo E-R (20 tablas, ver `docs/MODELO.md`)
- [x] `db/schema.sql`: tablas, claves, restricciones, índices y seguridad RLS
- [x] `db/storage.sql`: bucket privado `privado` con carpeta por usuario
- [x] `db/seed/catalogo_ejercicios.sql`: 12 ejercicios básicos (reejecutable)
- [x] Pruebas de base de datos en PostgreSQL 16 local con datos ficticios: 17/17 superadas
      (`bash tests/db/run.sh`)
- [x] Configuración: `.gitignore`, `.streamlit/secrets.toml.example`, `requirements.txt`
- [x] Capa de conexión `src/cima/db.py` (RLS aplicado a cada operación)

- [x] Supabase: 21 tablas con RLS, 33 políticas, bucket `privado`, 12 ejercicios; asesor de seguridad sin avisos (solo un INFO intencionado)
- [x] Interfaz V1: login, perfil+foto, registrar sesión, historial, progreso, importar CSV
- [x] Pruebas Python de importación y reglas: 9/9; consultas SQL de la app probadas con RLS en PostgreSQL local
- [x] Desplegado (Python 3.12.16, Streamlit 1.68.0). Corregido fallo del formulario de perfil.
- [x] Verificado en producción con la cuenta real: inicio de sesión, perfil, foto en bucket privado,
      sesión manual, importación CSV sin duplicados, récords, persistencia tras reinicio
- [x] Calendario: vista mensual (sesiones hechas, eventos, fechas límite), eventos con estado,
      objetivos con progreso; agenda de 7 días en Inicio. Pruebas 14/14 + SQL con RLS en local
- [x] Corrección: los textos vacíos ya no aparecen como "nan"
- [x] Calendario verificado en producción (Inicio sin errores; vista mensual con 💪 los días 1 y 7)
- [x] Corregido: Streamlit Cloud no recargaba src/ al publicar. Regla: cada publicación cambia la
      línea "Publicado:" de requirements.txt para forzar un reinicio completo
- [x] Series planificadas en entrenos: al pulsar Hecho se registran solas como sesión (migración 003,
      aplicada en Supabase; probada en local con RLS y sin duplicados al repetir)
- [x] Bloque social: Comunidad (muro, publicar con foto y sesión compartida, me gusta, seguir),
      Quedadas (apuntarse con control de plazas), Administración de gimnasios (solo admin).
      Migración 004 en Supabase; 34 pruebas de base de datos (17 sociales) superadas en local.
- [x] Privacidad reforzada: ya nadie puede leer el email ni la fecha de nacimiento de otro usuario
- [x] El usuario propietario es administrador (tabla app_admin)
- [x] Del prototipo: entreno rápido serie a serie con última marca y récord, montaña (altitud, racha,
      niveles), estilo (azul/dorado, DM Sans y Bricolage Grotesque, modo oscuro), menú en secciones
      (Agenda, Entreno, Social, Salud, Cuenta), catálogo de 41 ejercicios, Salud (evaluación, plan de
      calorías y macros, comidas). Migración 005 en Supabase. Pruebas: 19 Python + 34 BD
- [x] Logros automáticos (11): se conceden al guardar datos; página Logros; los ya cumplidos se
      concedieron al aplicar la migración 006. Pruebas: 19 Python + 42 BD
- [x] Modo Pro: pago con Stripe Payment Link (client_reference_id = usuario), función stripe-webhook en
      Supabase (firma verificada), Pro automático; análisis corporal con IA (consentimiento, fotos
      reducidas, tope 20/mes en la base). Migración 008. Pruebas: 23 Python + 51 BD

- [x] Pantalla de entrada con pestaña «Crear cuenta» (registro libre)
- [x] CLAUDE.md / AGENTS.md: instrucciones para que la IA modifique y publique la app

- [x] Resumen automático diario de sesiones de más de 3 meses (pg_cron en Supabase). Pruebas BD: 5 bloques superados
- [x] Borrar análisis corporales (con sus fotos)

## Pendiente
- [ ] Decisiones del usuario (ver abajo)
- [x] Usuario: cerrar sesión y volver a entrar
- [x] Usuario: probar desde el móvil (se ve bien)
- [ ] Usuario: dar de alta sus gimnasios y probar Comunidad y Quedadas
- [ ] Usuario: probar Entreno rápido, la montaña y Salud
- [x] Stripe (modo prueba): producto ApexFit PRO 9,99 €/mes, Payment Link, portal (cancelar al final del periodo), webhook
- [x] Secreto STRIPE_WEBHOOK_SECRET en Supabase (la clave secreta de Stripe no hace falta)
- [x] Modo demostración del análisis IA (sin clave): resultado de EJEMPLO marcado «🧪 Demostración», sin coste
- [x] Análisis IA con Gemini (nivel gratuito de Google) si hay GEMINI_API_KEY; Claude si hay ANTHROPIC_API_KEY; si no, demostración
- [ ] Usuario: crear clave gratuita en Google AI Studio y ponerla en Streamlit → Secrets (GEMINI_API_KEY)
- [ ] Probar un análisis real con Gemini (posibles restricciones del nivel gratuito en la UE)
- [x] Pago de prueba de principio a fin: suscripción activa guardada desde Stripe (tras dar permiso a service_role)
- [ ] Antes de cobrar de verdad: alta como vendedor, IVA/facturas (gestor), pasar Stripe a modo real
- [ ] Opcional: protección de contraseñas filtradas (aviso del asesor de Supabase)

## Decisiones tomadas
- Publicar = push a main + actualizar la línea "Publicado:" de requirements.txt.
- Python 3.12 en Streamlit Cloud (se elige en *Advanced settings*; runtime.txt no se respeta).
- Conexión por *Session pooler* de Supabase (IPv4, puerto 5432).
- Autenticación con Supabase Auth (no se construye un sistema propio).
- Secretos: solo URL de BD, URL del proyecto y clave **pública**. La clave secreta
  (service_role) no se usa en la app.
- "Récord (sí/no)" se calcula (vista `v_serie`), no se guarda.
- Administradores en la tabla `app_admin`, gestionable solo desde el panel de Supabase.

- Registro LIBRE desde la app (decisión del usuario 08/12/2026; antes era por invitación); V1 = entrenamiento;
  funciones Pro con IA y cobro fuera de la V1.
- Permisos: cada usuario edita solo sus datos; catálogo y suscripciones solo admin.

## Objetivos, plan y evaluación (13/12/2026, petición del profesor)
- Nueva página **Entreno → Objetivo y plan** (`pagina_plan`): 3 objetivos (hipertrofia, resistencia
  muscular, explosividad), cada uno con plan semanal de 3 sesiones, mesociclo de 8 semanas por fases,
  RIR por ejercicio y semana, descansos, progresión, descarga y fuentes científicas.
- El plan se programa en el Calendario (eventos con series planificadas, enlazados con `evento.id_plan`);
  al marcarlos como hechos se registran como sesión y cuentan para la adherencia.
- Evaluación cada 2 semanas (`evaluacion_plan`): tests objetivos por objetivo (+1RM estimado automático),
  sensaciones (mejora, comodidad, fatiga, recuperación) y recomendación: mantener / ajustar / descargar / cambiar.
- RIR en toda la app (registro rápido, Sesión completa, series planificadas, historial). Se guarda como
  RPE con la escala de Zourdos (RPE = 10 − RIR), así que los datos antiguos siguen valiendo.
- Migración 011 aplicada en Supabase (solo añade). Lógica en `src/cima/planes.py`, pruebas en
  `tests/test_planes.py` y `tests/db/test_plan.sql`.

## Técnica de ejercicios y limpieza visual (13/12/2026)
- Página **Ejercicios** y ventana «Cómo se hace» (al tocar un ejercicio del plan o desde Entreno):
  ilustración animada propia (`figuras.py`, sin imágenes de terceros), pasos, errores frecuentes,
  versión fácil y búsqueda de vídeos en YouTube. Fichas de los 52 ejercicios en `tecnica.py`.
- Menú lateral con todos los apartados visibles (`st.navigation(expanded=True)`) e iconos sobrios.
- Fuera la «montaña/cima»: en Entreno, resumen de la semana frente a la anterior. Logros renombrados
  (migración 012, solo textos; los códigos no cambian).
- Interfaz más limpia: sin emojis ni globos, avisos como notificaciones breves, calendario con puntos
  de color y leyenda, textos más directos.
