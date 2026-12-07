# ⛰️ ApexFit

App web para medir tus entrenos y mejorar hasta llegar a la cima.
Streamlit + Supabase (PostgreSQL, Auth y Storage) + SQLAlchemy.

## Qué hace la versión 1
- Inicio de sesión con cuentas creadas por el administrador (registro por invitación).
- Perfil con foto (bucket privado de Supabase).
- Registrar sesiones con sus series (opción de copiar la última sesión).
- Historial con detalle por sesión y récords calculados automáticamente.
- Progreso por ejercicio (filtro por grupo muscular, gráfica de kg máximos).
- Importar sesiones desde CSV con vista previa, errores por fila y sin duplicados al reintentar.
- Calendario: vista mensual, eventos y objetivos; entrenos planificados con series que se registran solas.
- Comunidad: seguir personas, publicar (texto, foto, sesión compartida) y me gusta.
- Entreno rápido serie a serie y «la montaña» (altitud, racha y niveles).
- Salud: evaluación, calorías y macros diarios, registro de comidas.
- Logros que se desbloquean solos.
- Quedadas en gimnasios con control de plazas.
- ApexFit Pro: suscripción con Stripe que activa cada usuario y análisis corporal con IA. Administración de gimnasios (solo administradores).

## Estructura
```
app/streamlit_app.py      Interfaz (archivo de entrada)
src/cima/config.py        Lectura de secretos
src/cima/db.py            Conexión; cada operación con los permisos del usuario (RLS)
src/cima/auth.py          Supabase Auth
src/cima/consultas.py     Lecturas y escrituras (parametrizadas, en transacción)
src/cima/reglas.py        Reglas de negocio
src/cima/importar.py      Lectura y validación de CSV
src/cima/archivos.py      Fotos en Storage
db/schema.sql             Crear una base nueva
db/migrations/            Cambios sobre bases existentes
db/storage.sql            Bucket privado y sus permisos
db/seed/                  Catálogo inicial de ejercicios
src/cima/vista_calendario.py  Cuadrícula del mes
src/cima/tablas.py        Conversión de resultados a tablas
src/cima/alimentos.py     Alimentos rápidos (valores aproximados)
src/cima/ia.py            Análisis corporal con la API de Claude
supabase/functions/       Función stripe-webhook (avisos de pago)
.streamlit/config.toml    Colores y tipografías (del prototipo)
tests/                    Pruebas (python -m pytest; bash tests/db/run.sh)
```

## Configuración
Copia `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml` y rellénalo
(ese archivo nunca se sube a GitHub). En Streamlit Community Cloud se pega el mismo
contenido en **Settings → Secrets**. Python **3.12**.

## Administración
- Crear una cuenta: Supabase → Authentication → Users → **Add user → Create new user**
  (marca *Auto Confirm User*). La persona cambia la contraseña en *Mi perfil*.
- Hacer administrador a alguien: Supabase → SQL Editor →
  `insert into app_admin select id from auth.users where email = 'correo@ejemplo.com';`
- Añadir ejercicios al catálogo: Supabase → Table Editor → `ejercicio`.

## Publicar cambios
Cada `git push` a `main` actualiza la app en Streamlit Cloud. Streamlit Cloud, sin
embargo, no recarga los módulos de `src/` si solo cambia el código: la app mezclaría
versiones y fallaría. Por eso, en cada publicación se actualiza la línea
"Publicado: …" de `requirements.txt`, lo que obliga a un reinicio completo.
