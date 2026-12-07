# CIMA · Registro del proyecto

## Dónde está cada cambio
| Ámbito | Estado |
|---|---|
| Local (espacio de trabajo de Claude) | Estructura, esquema SQL, pruebas, configuración |
| GitHub | Pendiente: conectar GitHub en claude.ai |
| Supabase | Esquema, seguridad, bucket privado y catálogo aplicados (proyecto `docaizryljmipfhxaear`, eu-west-1) |
| Internet (Streamlit Cloud) | Pendiente |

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

## Pendiente
- [ ] Decisiones del usuario (ver abajo)
- [ ] Repositorio en GitHub y primer push
- [ ] Interfaz V1 en Streamlit (inicio de sesión, perfil, registrar sesión, historial, importar CSV)
- [ ] Despliegue en Streamlit Community Cloud y verificación

## Decisiones tomadas
- Python 3.12 en Streamlit Cloud (se elige en *Advanced settings*; runtime.txt no se respeta).
- Conexión por *Session pooler* de Supabase (IPv4, puerto 5432).
- Autenticación con Supabase Auth (no se construye un sistema propio).
- Secretos: solo URL de BD, URL del proyecto y clave **pública**. La clave secreta
  (service_role) no se usa en la app.
- "Récord (sí/no)" se calcula (vista `v_serie`), no se guarda.
- Administradores en la tabla `app_admin`, gestionable solo desde el panel de Supabase.

## Decisiones pendientes
- ¿Quién puede registrarse? (abierto / solo invitados)
- Alcance de la V1
- Funciones Pro con IA y cobro de suscripción
