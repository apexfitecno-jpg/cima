# ApexFit · Instrucciones para la IA que modifique esta app

App web de entrenamiento en **Streamlit** (Python 3.12) + **Supabase** (PostgreSQL, Auth, Storage).
Publicada en https://cima-entrenos.streamlit.app desde la rama `main` de este repositorio.

## Dónde está cada cosa
- `app/streamlit_app.py` — toda la interfaz (páginas, menú, textos). La mayoría de cambios van aquí.
  El nombre visible de la app está en la constante `NOMBRE_APP`.
- `.streamlit/config.toml` — colores y tipografías.
- `src/cima/consultas.py` — consultas SQL (parametrizadas; cada una con los permisos del usuario).
- `src/cima/reglas.py` — reglas de negocio y cálculos (montaña, nutrición…).
- `src/cima/planes.py` — objetivos (hipertrofia, resistencia, explosividad), planes semanales, fases,
  RIR, tests y reglas de la evaluación del plan, con sus fuentes científicas.
- `src/cima/tecnica.py` (fichas de técnica de cada ejercicio) y `src/cima/figuras.py` (ilustraciones
  animadas en SVG propio, una por patrón de movimiento).
- `db/schema.sql` y `db/migrations/` — base de datos. **No cambies la base salvo que se pida**;
  si hace falta, crea una migración nueva y aplícala también en Supabase.

## Cómo publicar un cambio (obligatorio seguir los 4 pasos)
1. Haz el cambio.
2. Comprueba: `python3 -m py_compile app/streamlit_app.py src/cima/*.py` y `python3 -m pytest -q tests`.
3. **Cambia la segunda línea de `requirements.txt`** (`# Publicado: …`) poniendo la fecha y hora actuales.
   Sin esto Streamlit Cloud no reinicia la app y mezcla versiones antiguas y nuevas de `src/`.
4. `git commit` y `git push` a `main`. La app se actualiza sola en 1–2 minutos
   (al reiniciarse, los usuarios tienen que volver a iniciar sesión: es normal).

## Reglas
- Nunca subir secretos (`.streamlit/secrets.toml`, claves `sk_`, `whsec_`, `sk-ant-`).
- Textos de la app en español.
- No tocar los datos reales de Supabase para probar.
