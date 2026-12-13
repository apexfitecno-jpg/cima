-- =====================================================================
--  CIMA · Script de creación de una base NUEVA (Supabase / PostgreSQL 15+)
--  Corresponde al modelo entidad-correspondencia "Modelo E-R v1".
--  No usar sobre una base existente con datos: para eso están las migraciones
--  de db/migrations/.
--
--  Convenciones:
--   * Nombres sin tildes ni espacios (id_sesion, no Id_sesión).
--   * Una columna NULL significa "dato desconocido"; nunca se rellena con
--     valores inventados.
--   * usuario.id_usuario es el mismo UUID que auth.users (cuenta de Supabase Auth).
--   * Fotos y vídeos: se guarda la RUTA dentro del bucket privado "privado",
--     nunca el archivo en la base.
-- =====================================================================

begin;

-- ---------------------------------------------------------------------
-- 0. Administradores (sin políticas de escritura: solo se gestiona desde
--    el panel de Supabase, así nadie puede hacerse admin a sí mismo)
-- ---------------------------------------------------------------------
-- Funciones auxiliares fuera del esquema que expone la API
create schema if not exists interno;
grant usage on schema interno to authenticated;

create table public.app_admin (
    id_usuario uuid primary key references auth.users (id) on delete cascade
);

create or replace function interno.es_admin() returns boolean
    language sql stable security definer set search_path = public
as $$ select exists (select 1 from public.app_admin where id_usuario = auth.uid()) $$;

-- ---------------------------------------------------------------------
-- USUARIO
-- ---------------------------------------------------------------------
create table public.usuario (
    id_usuario          uuid primary key references auth.users (id) on delete cascade,
    nombre              text not null check (length(trim(nombre)) > 0),
    email               text not null unique,
    fecha_nacimiento    date check (fecha_nacimiento > date '1900-01-01'),
    foto                text,                       -- ruta en Storage
    nivel_experiencia   text check (nivel_experiencia in ('principiante','intermedio','avanzado')),
    creado_en           timestamptz not null default now()
);

-- =====================================================================
-- 1 · CALENDARIO
-- =====================================================================
create table public.objetivo (
    id_objetivo   bigint generated always as identity primary key,
    id_usuario    uuid not null references public.usuario on delete cascade,
    descripcion   text not null check (length(trim(descripcion)) > 0),
    valor_meta    numeric(10,2),
    fecha_limite  date,
    progreso      numeric(5,2) check (progreso between 0 and 100)   -- % ; NULL = sin medir
);

create table public.evento (
    id_evento   bigint generated always as identity primary key,
    id_usuario  uuid not null references public.usuario on delete cascade,
    titulo      text not null check (length(trim(titulo)) > 0),
    tipo        text not null check (tipo in ('entreno','evento','meta')),
    fecha       date not null,
    hora        time,
    estado      text not null default 'pendiente'
                check (estado in ('pendiente','hecho','cancelado'))
);

-- =====================================================================
-- 2 · ENTRENAMIENTO
-- =====================================================================
create table public.ejercicio (
    id_ejercicio        bigint generated always as identity primary key,
    nombre              text not null unique check (length(trim(nombre)) > 0),
    grupo_muscular      text,
    material            text,
    nivel_dificultad    text check (nivel_dificultad in ('principiante','intermedio','avanzado')),
    video_demostrativo  text                                -- URL pública o ruta en Storage
);

create table public.sesion (
    id_sesion        bigint generated always as identity primary key,
    id_usuario       uuid not null references public.usuario on delete cascade,
    fecha            date not null,
    hora_inicio      time,
    duracion_min     integer check (duracion_min > 0 and duracion_min <= 24*60),
    nombre_objetivo  text,
    notas            text,
    -- Evita duplicar una sesión al reintentar una importación
    constraint sesion_unica unique nulls not distinct (id_usuario, fecha, hora_inicio, nombre_objetivo)
);

create table public.serie (
    id_serie      bigint generated always as identity primary key,
    id_sesion     bigint not null references public.sesion on delete cascade,
    id_ejercicio  bigint not null references public.ejercicio on delete restrict,
    numero_serie  smallint not null check (numero_serie > 0),
    repeticiones  smallint not null check (repeticiones >= 0),
    kg            numeric(6,2) check (kg >= 0),           -- NULL = peso corporal / desconocido
    rpe           numeric(3,1) check (rpe between 1 and 10),
    constraint serie_unica unique (id_sesion, id_ejercicio, numero_serie)
);
-- "Récord (sí/no)" del modelo NO se guarda: se calcula en la vista v_serie
-- para que nunca quede desactualizado si se corrige o borra una serie.

create table public.logro (
    id_logro     bigint generated always as identity primary key,
    nombre       text not null unique,
    descripcion  text,
    condicion    text,          -- descripción legible; la evaluación automática llegará más adelante
    icono        text
);

-- CONSIGUE (m:n)
create table public.usuario_logro (
    id_usuario   uuid   not null references public.usuario on delete cascade,
    id_logro     bigint not null references public.logro on delete cascade,
    conseguido_en timestamptz not null default now(),
    primary key (id_usuario, id_logro)
);

-- SIGUE (m:n reflexiva)
create table public.seguimiento (
    id_usuario_seguidor uuid not null references public.usuario on delete cascade,
    id_usuario_seguido  uuid not null references public.usuario on delete cascade,
    desde               timestamptz not null default now(),
    primary key (id_usuario_seguidor, id_usuario_seguido),
    check (id_usuario_seguidor <> id_usuario_seguido)
);

-- =====================================================================
-- 3 · SOCIAL
-- =====================================================================
create table public.publicacion (
    id_publicacion  bigint generated always as identity primary key,
    id_usuario      uuid not null references public.usuario on delete cascade,
    texto           text,
    foto            text,
    fecha_hora      timestamptz not null default now(),
    check (texto is not null or foto is not null)
);

-- COMPARTE (sesión 1 : n publicación, en tabla propia según el modelo)
create table public.publicacion_sesion (
    id_publicacion bigint primary key references public.publicacion on delete cascade,
    id_sesion      bigint not null references public.sesion on delete cascade
);

-- ME GUSTA (m:n)
create table public.me_gusta (
    id_usuario     uuid   not null references public.usuario on delete cascade,
    id_publicacion bigint not null references public.publicacion on delete cascade,
    primary key (id_usuario, id_publicacion)
);

create table public.gimnasio (
    id_gimnasio  bigint generated always as identity primary key,
    nombre       text not null,
    direccion    text,
    latitud      numeric(9,6) check (latitud between -90 and 90),
    longitud     numeric(9,6) check (longitud between -180 and 180),
    horario      text,
    unique (nombre, direccion)
);

create table public.quedada (
    id_quedada    bigint generated always as identity primary key,
    id_usuario    uuid   not null references public.usuario on delete cascade,  -- organizador
    id_gimnasio   bigint not null references public.gimnasio on delete restrict,
    fecha         date   not null,
    hora          time   not null,
    tipo_entreno  text,
    plazas        smallint not null check (plazas > 0)
);

-- PARTICIPA (m:n con atributo Estado)
create table public.participacion (
    id_usuario  uuid   not null references public.usuario on delete cascade,
    id_quedada  bigint not null references public.quedada on delete cascade,
    estado      text not null default 'apuntado'
                check (estado in ('apuntado','confirmado','cancelado')),
    primary key (id_usuario, id_quedada)
);

-- Regla: no superar las plazas de la quedada
create or replace function interno.comprobar_plazas() returns trigger
    language plpgsql security definer set search_path = public
as $$
declare ocupadas int; maximo int;
begin
    if new.estado = 'cancelado' then return new; end if;
    select plazas into maximo from quedada where id_quedada = new.id_quedada for update;
    select count(*) into ocupadas from participacion
     where id_quedada = new.id_quedada and estado <> 'cancelado'
       and id_usuario <> new.id_usuario;
    if ocupadas >= maximo then
        raise exception 'La quedada % no tiene plazas libres (%/%).', new.id_quedada, ocupadas, maximo
            using errcode = 'check_violation';
    end if;
    return new;
end $$;

create trigger trg_participacion_plazas
    before insert or update of estado on public.participacion
    for each row execute function interno.comprobar_plazas();

-- =====================================================================
-- 4 · TRACKING CON IA (Pro)
-- =====================================================================
create table public.suscripcion (
    id_suscripcion bigint generated always as identity primary key,
    id_usuario     uuid not null references public.usuario on delete cascade,
    plan           text not null default 'pro' check (plan in ('pro')),
    fecha_inicio   date not null,
    fecha_fin      date,
    precio         numeric(8,2) check (precio >= 0),
    estado         text not null default 'activa' check (estado in ('activa','cancelada','caducada')),
    check (fecha_fin is null or fecha_fin >= fecha_inicio)
);

create table public.evaluacion (
    id_evaluacion    bigint generated always as identity primary key,
    id_usuario       uuid not null references public.usuario on delete cascade,
    fecha            date not null default current_date,
    peso_kg          numeric(5,2) check (peso_kg > 0 and peso_kg < 500),
    altura_cm        numeric(5,1) check (altura_cm > 0 and altura_cm < 300),
    nivel_actividad  text check (nivel_actividad in ('sedentario','ligero','moderado','alto','muy alto')),
    objetivo         text
);

create table public.plan_nutricional (
    id_plan         bigint generated always as identity primary key,
    id_evaluacion   bigint not null references public.evaluacion on delete cascade,
    fecha           date not null default current_date,
    calorias        integer check (calorias >= 0),
    proteinas_g     numeric(6,1) check (proteinas_g >= 0),
    carbohidratos_g numeric(6,1) check (carbohidratos_g >= 0),
    grasas_g        numeric(6,1) check (grasas_g >= 0)
);

create table public.analisis_corporal (
    id_analisis          bigint generated always as identity primary key,
    id_usuario           uuid not null references public.usuario on delete cascade,
    fecha                date not null default current_date,
    foto_frontal         text,
    foto_lateral         text,
    grasa_estimada_pct   numeric(4,1) check (grasa_estimada_pct between 0 and 80),
    medidas              jsonb,          -- p. ej. {"cintura_cm": 82, "pecho_cm": 100}
    comentario_ia        text
);

create table public.comida (
    id_comida       bigint generated always as identity primary key,
    id_usuario      uuid not null references public.usuario on delete cascade,
    fecha           date not null,
    hora            time,
    alimento        text not null,
    calorias        integer check (calorias >= 0),
    proteinas_g     numeric(6,1) check (proteinas_g >= 0),
    carbohidratos_g numeric(6,1) check (carbohidratos_g >= 0),
    grasas_g        numeric(6,1) check (grasas_g >= 0)
);

-- ---------------------------------------------------------------------
-- Índices para las claves foráneas más consultadas
-- ---------------------------------------------------------------------
create index on public.objetivo (id_usuario);
create index on public.evento (id_usuario, fecha);
create index on public.sesion (id_usuario, fecha);
create index on public.serie (id_ejercicio);
create index on public.publicacion (id_usuario, fecha_hora desc);
create index on public.publicacion_sesion (id_sesion);
create index on public.quedada (id_gimnasio, fecha);
create index on public.participacion (id_quedada);
create index on public.evaluacion (id_usuario, fecha);
create index on public.plan_nutricional (id_evaluacion);
create index on public.comida (id_usuario, fecha);
create index on public.analisis_corporal (id_usuario, fecha);
create index on public.suscripcion (id_usuario);

-- ---------------------------------------------------------------------
-- Vista: series con récord calculado (mayor kg del usuario en ese ejercicio
-- hasta esa sesión inclusive). security_invoker => respeta RLS.
-- ---------------------------------------------------------------------
create view public.v_serie with (security_invoker = true) as
select s.*, se.id_usuario, se.fecha, e.nombre as ejercicio,
       (s.kg is not null and not exists (
            select 1 from public.serie s2 join public.sesion se2 using (id_sesion)
             where se2.id_usuario = se.id_usuario and s2.id_ejercicio = s.id_ejercicio
               and s2.kg >= s.kg
               and (se2.fecha, coalesce(se2.hora_inicio, time '00:00'), s2.id_sesion, s2.numero_serie)
                 < (se.fecha, coalesce(se.hora_inicio, time '00:00'), s.id_sesion, s.numero_serie))
       ) as es_record
from public.serie s
join public.sesion se using (id_sesion)
join public.ejercicio e using (id_ejercicio);

-- =====================================================================
-- SEGURIDAD: Row Level Security (los permisos se comprueban EN EL SERVIDOR)
-- =====================================================================
do $$
declare t text;
begin
  foreach t in array array['app_admin','usuario','objetivo','evento','ejercicio','sesion','serie',
     'logro','usuario_logro','seguimiento','publicacion','publicacion_sesion','me_gusta',
     'gimnasio','quedada','participacion','suscripcion','evaluacion','plan_nutricional',
     'analisis_corporal','comida']
  loop
    execute format('alter table public.%I enable row level security', t);
  end loop;
end $$;

-- Perfiles: cualquiera con sesión ve nombre/foto (necesario para lo social);
-- cada uno solo crea y edita el suyo.
create policy usuario_leer   on public.usuario for select to authenticated using (true);
create policy usuario_crear  on public.usuario for insert to authenticated with check (id_usuario = auth.uid());
create policy usuario_editar on public.usuario for update to authenticated
    using (id_usuario = auth.uid()) with check (id_usuario = auth.uid());

-- Tablas privadas "del propio usuario": solo su dueño las ve y modifica
do $$
declare t text;
begin
  foreach t in array array['objetivo','evento','sesion','evaluacion','analisis_corporal','comida']
  loop
    execute format($p$create policy %1$s_propio on public.%1$I for all to authenticated
                     using (id_usuario = auth.uid()) with check (id_usuario = auth.uid())$p$, t);
  end loop;
end $$;

-- Suscripción: el usuario la consulta; solo un administrador la da de alta o modifica
create policy suscripcion_leer on public.suscripcion for select to authenticated
    using (id_usuario = auth.uid() or interno.es_admin());
create policy suscripcion_admin on public.suscripcion for all to authenticated
    using (interno.es_admin()) with check (interno.es_admin());

-- Series y planes: heredan el dueño de la sesión / evaluación
create policy serie_propia on public.serie for all to authenticated
    using (exists (select 1 from public.sesion s where s.id_sesion = serie.id_sesion and s.id_usuario = auth.uid()))
    with check (exists (select 1 from public.sesion s where s.id_sesion = serie.id_sesion and s.id_usuario = auth.uid()));
create policy plan_propio on public.plan_nutricional for all to authenticated
    using (exists (select 1 from public.evaluacion e where e.id_evaluacion = plan_nutricional.id_evaluacion and e.id_usuario = auth.uid()))
    with check (exists (select 1 from public.evaluacion e where e.id_evaluacion = plan_nutricional.id_evaluacion and e.id_usuario = auth.uid()));

-- Catálogos (ejercicios, logros, gimnasios): todos leen, solo administradores escriben
do $$
declare t text;
begin
  foreach t in array array['ejercicio','logro','gimnasio']
  loop
    execute format('create policy %1$s_leer on public.%1$I for select to authenticated using (true)', t);
    execute format('create policy %1$s_admin on public.%1$I for all to authenticated using (interno.es_admin()) with check (interno.es_admin())', t);
  end loop;
end $$;

-- Logros conseguidos: visibles para todos; los asigna un administrador
create policy usuario_logro_leer  on public.usuario_logro for select to authenticated using (true);
create policy usuario_logro_admin on public.usuario_logro for all to authenticated
    using (interno.es_admin()) with check (interno.es_admin());

-- Seguir: visible para todos; cada uno gestiona a quién sigue
create policy seguimiento_leer on public.seguimiento for select to authenticated using (true);
create policy seguimiento_propio on public.seguimiento for all to authenticated
    using (id_usuario_seguidor = auth.uid()) with check (id_usuario_seguidor = auth.uid());

-- Publicaciones: visibles para usuarios con sesión; cada uno gestiona las suyas
create policy publicacion_leer on public.publicacion for select to authenticated using (true);
create policy publicacion_propia on public.publicacion for all to authenticated
    using (id_usuario = auth.uid()) with check (id_usuario = auth.uid());
create policy pub_sesion_leer on public.publicacion_sesion for select to authenticated using (true);
create policy pub_sesion_propia on public.publicacion_sesion for all to authenticated
    using (exists (select 1 from public.publicacion p where p.id_publicacion = publicacion_sesion.id_publicacion and p.id_usuario = auth.uid()))
    with check (
        exists (select 1 from public.publicacion p where p.id_publicacion = publicacion_sesion.id_publicacion and p.id_usuario = auth.uid())
        and exists (select 1 from public.sesion s where s.id_sesion = publicacion_sesion.id_sesion and s.id_usuario = auth.uid()));
create policy me_gusta_leer on public.me_gusta for select to authenticated using (true);
create policy me_gusta_propio on public.me_gusta for all to authenticated
    using (id_usuario = auth.uid()) with check (id_usuario = auth.uid());

-- Quedadas: visibles para todos; las gestiona su organizador
create policy quedada_leer on public.quedada for select to authenticated using (true);
create policy quedada_propia on public.quedada for all to authenticated
    using (id_usuario = auth.uid()) with check (id_usuario = auth.uid());
create policy participacion_leer on public.participacion for select to authenticated using (true);
create policy participacion_propia on public.participacion for all to authenticated
    using (id_usuario = auth.uid()) with check (id_usuario = auth.uid());

-- Permisos de tabla para el rol "authenticated" (RLS filtra las filas)
grant usage on schema public to authenticated;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant usage, select on all sequences in schema public to authenticated;
revoke all on public.app_admin from authenticated;
grant select on public.v_serie to authenticated;
-- Los visitantes sin sesión (anon) no tienen acceso a ninguna tabla
revoke all on all tables in schema public from anon;
revoke all on function interno.es_admin() from public, anon;
grant execute on function interno.es_admin() to authenticated;
revoke all on function interno.comprobar_plazas() from public, anon, authenticated;
comment on table public.app_admin is 'Sin políticas a propósito: solo se gestiona desde el panel de Supabase.';

-- =====================================================================
-- Series planificadas (migración 003, integrada aquí para bases nuevas)
-- =====================================================================
-- Series planificadas en un evento de tipo "entreno". Al marcarlo como hecho, la app
-- las copia a una sesión real y guarda el enlace en evento.id_sesion (para no registrarla dos veces).
-- Solo añade: no borra ni cambia datos existentes.

create table public.evento_serie (
    id_evento_serie bigint generated always as identity primary key,
    id_evento     bigint not null references public.evento on delete cascade,
    id_ejercicio  bigint not null references public.ejercicio on delete restrict,
    numero_serie  smallint not null check (numero_serie > 0),
    repeticiones  smallint not null check (repeticiones >= 0),
    kg            numeric(6,2) check (kg >= 0),
    rpe           numeric(3,1) check (rpe between 1 and 10),
    constraint evento_serie_unica unique (id_evento, id_ejercicio, numero_serie)
);
create index on public.evento_serie (id_evento);

alter table public.evento
    add column id_sesion bigint unique references public.sesion on delete set null;

alter table public.evento_serie enable row level security;
create policy evento_serie_propia on public.evento_serie for all to authenticated
    using (exists (select 1 from public.evento e where e.id_evento = evento_serie.id_evento and e.id_usuario = auth.uid()))
    with check (exists (select 1 from public.evento e where e.id_evento = evento_serie.id_evento and e.id_usuario = auth.uid()));
grant select, insert, update, delete on public.evento_serie to authenticated;
revoke all on public.evento_serie from anon;

-- Un evento solo puede enlazarse a una sesión del mismo usuario
drop policy evento_propio on public.evento;
create policy evento_propio on public.evento for all to authenticated
    using (id_usuario = auth.uid())
    with check (id_usuario = auth.uid() and (id_sesion is null or exists (
        select 1 from public.sesion s where s.id_sesion = evento.id_sesion and s.id_usuario = auth.uid())));

-- =====================================================================
-- Bloque social (migración 004, integrada aquí para bases nuevas)
-- =====================================================================
-- Bloque social. Solo cambia permisos y añade funciones; no borra ni modifica datos.

-- 1) Privacidad: antes cualquier usuario con sesión podía leer la fila completa de otro
--    (incluido su email y fecha de nacimiento). Ahora cada uno lee solo la suya, y de los
--    demás solo se ve nombre y nivel, a través de una función fuera de la API pública.
drop policy usuario_leer on public.usuario;
create policy usuario_leer on public.usuario for select to authenticated using (id_usuario = auth.uid());

create or replace function interno.perfiles_publicos()
    returns table (id_usuario uuid, nombre text, nivel_experiencia text)
    language sql stable security definer set search_path = public
as $$ select id_usuario, nombre, nivel_experiencia from public.usuario $$;
revoke all on function interno.perfiles_publicos() from public, anon;
grant execute on function interno.perfiles_publicos() to authenticated;

-- 2) COMPARTE: una sesión compartida en una publicación la pueden ver los demás (solo lectura)
--    (la comprobación va en una función para no crear un bucle entre las políticas de
--     sesion y publicacion_sesion, que se consultan mutuamente)
create or replace function interno.sesion_compartida(p_id_sesion bigint) returns boolean
    language sql stable security definer set search_path = public
as $$ select exists (select 1 from public.publicacion_sesion where id_sesion = p_id_sesion) $$;
revoke all on function interno.sesion_compartida(bigint) from public, anon;
grant execute on function interno.sesion_compartida(bigint) to authenticated;

create policy sesion_compartida_leer on public.sesion for select to authenticated
    using (interno.sesion_compartida(id_sesion));
create policy serie_compartida_leer on public.serie for select to authenticated
    using (interno.sesion_compartida(id_sesion));


-- =====================================================================
-- Salud (migración 005, integrada aquí para bases nuevas)
-- =====================================================================
-- 1) Evaluación: sexo y edad usados en la fórmula de calorías (decisión del usuario, 07/12/2026).
--    Se guardan en cada evaluación (foto del momento); no se muestran a otros usuarios.
alter table public.evaluacion
    add column sexo text check (sexo in ('hombre', 'mujer')),
    add column edad smallint check (edad between 10 and 100);


-- =====================================================================
-- Logros automáticos (migración 006, integrada aquí para bases nuevas)
-- =====================================================================
-- Logros automáticos. LOGRO.condicion sigue siendo el texto legible; se añade `codigo` para que
-- la base sepa comprobarlo. Los logros sin código los sigue asignando un administrador a mano.
-- Solo añade: no borra ni cambia datos existentes.

alter table public.logro add column codigo text unique;

insert into public.logro (codigo, nombre, descripcion, condicion, icono) values
  ('primera_serie',       'Primer paso',        'Tu primera serie registrada.',            'Registrar 1 serie',                          '🥾'),
  ('primer_record',       'Superación',         'Superaste tu marca en un ejercicio.',     'Levantar más kg que tu máximo anterior',     '🏆'),
  ('racha_3',             'Constancia',         'Tres días seguidos entrenando.',          'Entrenar 3 días seguidos',                   '🔥'),
  ('racha_7',             'Semana de hierro',   'Siete días seguidos entrenando.',         'Entrenar 7 días seguidos',                   '⚡'),
  ('sesiones_10',         'Mochila llena',      'Diez sesiones completadas.',              'Completar 10 sesiones con series',           '🎒'),
  ('altitud_500',         'Primer campamento',  'Llegaste a 500 m de altitud.',            'Mover 5.000 kg en total',                    '⛺'),
  ('altitud_2000',        'Cima',               'Alcanzaste el nivel Cima: 2.000 m.',      'Mover 20.000 kg en total',                   '🏔️'),
  ('primer_objetivo',     'Rumbo fijado',       'Te pusiste tu primer objetivo.',          'Crear un objetivo en el calendario',         '🎯'),
  ('primera_publicacion', 'A la vista',         'Tu primera publicación en la comunidad.', 'Publicar en Comunidad',                      '📣'),
  ('primera_quedada',     'En cordada',         'Te apuntaste a entrenar en grupo.',       'Apuntarse a una quedada',                    '🤝'),
  ('primer_plan',         'Combustible',        'Completaste tu evaluación de salud.',     'Hacer la evaluación en Salud',               '🥗')
on conflict (nombre) do update set codigo = excluded.codigo, descripcion = excluded.descripcion,
    condicion = excluded.condicion, icono = excluded.icono;

-- Qué logros con código cumple un usuario (solo lectura; uso interno)
create or replace function interno.logros_cumplidos(u uuid) returns setof text
    language sql stable security definer set search_path = public
as $$
  with mis_series as (
      select s.id_serie, s.id_ejercicio, s.kg, s.repeticiones, se.fecha, se.id_sesion
      from serie s join sesion se using (id_sesion) where se.id_usuario = u),
  dias as (select distinct fecha from mis_series),
  islas as (select fecha - (row_number() over (order by fecha))::int as grupo from dias),
  datos as (
      select (select count(*) from mis_series) as n_series,
             (select count(distinct id_sesion) from mis_series) as n_sesiones,
             (select coalesce(sum(repeticiones * kg), 0) / 10 from mis_series) as altitud,
             (select coalesce(max(c), 0) from (select count(*) c from islas group by grupo) x) as mejor_racha,
             exists (select 1 from mis_series a where a.kg is not null and a.kg > (
                         select max(b.kg) from mis_series b where b.id_ejercicio = a.id_ejercicio
                         and (b.fecha, b.id_serie) < (a.fecha, a.id_serie))) as supero_marca)
  select v.codigo from datos, lateral (values
      ('primera_serie',       n_series >= 1),
      ('primer_record',       supero_marca),
      ('racha_3',             mejor_racha >= 3),
      ('racha_7',             mejor_racha >= 7),
      ('sesiones_10',         n_sesiones >= 10),
      ('altitud_500',         altitud >= 500),
      ('altitud_2000',        altitud >= 2000),
      ('primer_objetivo',     exists (select 1 from objetivo where id_usuario = u)),
      ('primera_publicacion', exists (select 1 from publicacion where id_usuario = u)),
      ('primera_quedada',     exists (select 1 from participacion where id_usuario = u and estado <> 'cancelado')),
      ('primer_plan',         exists (select 1 from evaluacion where id_usuario = u))
  ) as v(codigo, cumplido)
  where v.cumplido
$$;
revoke all on function interno.logros_cumplidos(uuid) from public, anon, authenticated;

-- Concede al usuario que llama los logros que ya cumple y devuelve los NUEVOS.
-- Nadie puede concederse un logro que no cumple ni concedérselo a otra persona.
create or replace function interno.comprobar_logros() returns table (nombre text, icono text)
    language sql volatile security definer set search_path = public
as $$
  with nuevos as (
      insert into usuario_logro (id_usuario, id_logro)
      select auth.uid(), l.id_logro from logro l
      where auth.uid() is not null and l.codigo in (select interno.logros_cumplidos(auth.uid()))
      on conflict do nothing
      returning id_logro)
  select l.nombre, l.icono from nuevos join logro l using (id_logro) order by l.id_logro
$$;
revoke all on function interno.comprobar_logros() from public, anon;
grant execute on function interno.comprobar_logros() to authenticated;

-- Concede ya los logros que cumplen los usuarios actuales con sus datos existentes
insert into public.usuario_logro (id_usuario, id_logro)
select u.id_usuario, l.id_logro from public.usuario u join public.logro l
  on l.codigo in (select interno.logros_cumplidos(u.id_usuario))
on conflict do nothing;

-- =====================================================================
-- Modo Pro (migración 007, integrada aquí para bases nuevas)
-- =====================================================================
-- Modo Pro: suscripción pagada con Stripe y análisis corporal solo para Pro.
-- Solo añade columnas, funciones y restricciones; no borra ni cambia datos.

-- 1) Enlace con Stripe (lo rellena la función stripe-webhook; nadie más escribe aquí)
alter table public.suscripcion
    add column stripe_customer_id text,
    add column stripe_subscription_id text unique;

-- 2) ¿Tiene el usuario el Pro activo? (pagado y dentro del periodo)
create or replace function interno.es_pro(u uuid) returns boolean
    language sql stable security definer set search_path = public
as $$ select exists (select 1 from public.suscripcion
                     where id_usuario = u and estado = 'activa'
                       and (fecha_fin is null or fecha_fin >= current_date)) $$;
revoke all on function interno.es_pro(uuid) from public, anon;
grant execute on function interno.es_pro(uuid) to authenticated;

-- 3) Solo un usuario Pro puede guardar análisis corporales (comprobado en la base, no solo en la app)
create policy analisis_solo_pro on public.analisis_corporal as restrictive for insert to authenticated
    with check (interno.es_pro(auth.uid()));

-- 4) Tope de gasto en IA: máximo 20 análisis por usuario y mes
create or replace function interno.limite_analisis() returns trigger
    language plpgsql security definer set search_path = public
as $$
begin
    if (select count(*) from analisis_corporal
        where id_usuario = new.id_usuario
          and date_trunc('month', fecha) = date_trunc('month', new.fecha)) >= 20 then
        raise exception 'Has llegado al máximo de 20 análisis este mes.' using errcode = 'check_violation';
    end if;
    return new;
end $$;
revoke all on function interno.limite_analisis() from public, anon, authenticated;
create trigger trg_limite_analisis before insert on public.analisis_corporal
    for each row execute function interno.limite_analisis();

-- Permiso mínimo para la función stripe-webhook (migración 008)
do $$ begin if exists (select 1 from pg_roles where rolname = 'service_role') then
    grant select, insert, update on public.suscripcion to service_role;
end if; end $$;

-- =====================================================================
-- Resumen de sesiones antiguas (migración 009, integrada aquí para bases nuevas)
-- Programación diaria con pg_cron: ver db/migrations/README.md
-- =====================================================================
-- Resumen automático de sesiones antiguas (petición del usuario, 08/12/2026).
-- Cuando una sesión tiene más de 3 meses se conserva: la sesión (fecha, hora, nombre, duración,
-- notas) y, por cada ejercicio, el peso máximo y los kg movidos. Se BORRAN sus series
-- (repeticiones, nº de serie, RPE) y las series planificadas de eventos de más de 3 meses.
-- Montaña, logros, progreso y récords siguen dando los mismos valores porque suman lo resumido.

-- 1) Resumen por sesión y ejercicio (solo lo escribe la función de resumen)
create table public.sesion_ejercicio_resumen (
    id_sesion     bigint not null references public.sesion on delete cascade,
    id_ejercicio  bigint not null references public.ejercicio on delete restrict,
    kg_max        numeric(6,2) check (kg_max >= 0),
    volumen_kg    numeric(12,2) not null default 0 check (volumen_kg >= 0),
    primary key (id_sesion, id_ejercicio)
);
create index on public.sesion_ejercicio_resumen (id_ejercicio);
alter table public.sesion add column resumida_en timestamptz;

alter table public.sesion_ejercicio_resumen enable row level security;
create policy resumen_propio on public.sesion_ejercicio_resumen for select to authenticated
    using (exists (select 1 from public.sesion s where s.id_sesion = sesion_ejercicio_resumen.id_sesion
                   and s.id_usuario = auth.uid()));
create policy resumen_compartido on public.sesion_ejercicio_resumen for select to authenticated
    using (interno.sesion_compartida(id_sesion));
grant select on public.sesion_ejercicio_resumen to authenticated;
revoke all on public.sesion_ejercicio_resumen from anon;

-- 2) Vista unificada por sesión y ejercicio: detalle (series) + resumen
create view public.v_ejercicio_sesion with (security_invoker = true) as
with base as (
    select se.id_sesion, se.id_usuario, se.fecha, se.hora_inicio, s.id_ejercicio,
           max(s.kg) as kg_max, coalesce(sum(s.repeticiones * s.kg), 0) as volumen_kg,
           count(*) as n_series, false as resumida
    from public.serie s join public.sesion se using (id_sesion)
    group by se.id_sesion, s.id_ejercicio
    union all
    select se.id_sesion, se.id_usuario, se.fecha, se.hora_inicio, r.id_ejercicio,
           r.kg_max, r.volumen_kg, null::bigint, true
    from public.sesion_ejercicio_resumen r join public.sesion se using (id_sesion)
)
select b.*, e.nombre as ejercicio, e.grupo_muscular,
       (b.kg_max is not null and not exists (
            select 1 from base b2
            where b2.id_usuario = b.id_usuario and b2.id_ejercicio = b.id_ejercicio
              and b2.kg_max >= b.kg_max
              and (b2.fecha, coalesce(b2.hora_inicio, time '00:00'), b2.id_sesion)
                < (b.fecha, coalesce(b.hora_inicio, time '00:00'), b.id_sesion))) as es_record
from base b join public.ejercicio e using (id_ejercicio);
grant select on public.v_ejercicio_sesion to authenticated;

-- 3) Récords por serie: también cuentan los máximos de las sesiones ya resumidas
create or replace view public.v_serie with (security_invoker = true) as
select s.*, se.id_usuario, se.fecha, e.nombre as ejercicio,
       (s.kg is not null
        and not exists (
            select 1 from public.serie s2 join public.sesion se2 using (id_sesion)
             where se2.id_usuario = se.id_usuario and s2.id_ejercicio = s.id_ejercicio
               and s2.kg >= s.kg
               and (se2.fecha, coalesce(se2.hora_inicio, time '00:00'), s2.id_sesion, s2.numero_serie)
                 < (se.fecha, coalesce(se.hora_inicio, time '00:00'), s.id_sesion, s.numero_serie))
        and not exists (
            select 1 from public.sesion_ejercicio_resumen r join public.sesion se3 using (id_sesion)
             where se3.id_usuario = se.id_usuario and r.id_ejercicio = s.id_ejercicio
               and r.kg_max >= s.kg
               and (se3.fecha, coalesce(se3.hora_inicio, time '00:00'), se3.id_sesion)
                 < (se.fecha, coalesce(se.hora_inicio, time '00:00'), s.id_sesion))
       ) as es_record
from public.serie s
join public.sesion se using (id_sesion)
join public.ejercicio e using (id_ejercicio);

-- 4) Función que resume (idempotente: una sesión ya resumida no se toca)
create or replace function interno.resumir_sesiones_antiguas(meses int default 3) returns integer
    language plpgsql security definer set search_path = public
as $$
declare
    limite date := current_date - make_interval(months => meses);
    n integer;
begin
    drop table if exists _a_resumir;
    create temp table _a_resumir on commit drop as
        select se.id_sesion from sesion se
        where se.fecha < limite and se.resumida_en is null
          and exists (select 1 from serie s where s.id_sesion = se.id_sesion);

    -- Antes de borrar detalle: conceder los logros que ya se cumplen (p. ej. «Superación»
    -- dentro de una sesión), para que nadie los pierda al resumir.
    insert into usuario_logro (id_usuario, id_logro)
    select u.id_usuario, l.id_logro
    from (select distinct se.id_usuario from sesion se join _a_resumir a using (id_sesion)) u
    join logro l on l.codigo in (select interno.logros_cumplidos(u.id_usuario))
    on conflict do nothing;

    insert into sesion_ejercicio_resumen (id_sesion, id_ejercicio, kg_max, volumen_kg)
    select s.id_sesion, s.id_ejercicio, max(s.kg), coalesce(sum(s.repeticiones * s.kg), 0)
    from serie s join _a_resumir a using (id_sesion)
    group by s.id_sesion, s.id_ejercicio
    on conflict (id_sesion, id_ejercicio) do nothing;

    delete from serie s using _a_resumir a where s.id_sesion = a.id_sesion;
    update sesion se set resumida_en = now() from _a_resumir a where se.id_sesion = a.id_sesion;
    get diagnostics n = row_count;

    -- Series planificadas de eventos antiguos: ya no sirven
    delete from evento_serie es using evento ev
    where es.id_evento = ev.id_evento and ev.fecha < limite;
    return n;
end $$;
revoke all on function interno.resumir_sesiones_antiguas(int) from public, anon, authenticated;

-- 5) Logros: también cuentan las sesiones resumidas
create or replace function interno.logros_cumplidos(u uuid) returns setof text
    language sql stable security definer set search_path = public
as $$
  with mis as (
      select b.id_sesion, b.id_ejercicio, b.kg_max, b.volumen_kg, b.fecha, b.hora_inicio from (
          select se.id_sesion, s.id_ejercicio, max(s.kg) kg_max, coalesce(sum(s.repeticiones * s.kg), 0) volumen_kg,
                 se.fecha, se.hora_inicio
          from serie s join sesion se using (id_sesion) where se.id_usuario = u
          group by se.id_sesion, s.id_ejercicio
          union all
          select se.id_sesion, r.id_ejercicio, r.kg_max, r.volumen_kg, se.fecha, se.hora_inicio
          from sesion_ejercicio_resumen r join sesion se using (id_sesion) where se.id_usuario = u) b),
  -- marca superada dentro de una sesión con detalle (p. ej. 60 → 62,5 en la misma sesión)
  dentro as (
      select exists (select 1 from serie a join sesion sa using (id_sesion)
                     where sa.id_usuario = u and a.kg is not null and a.kg > (
                         select max(b.kg) from serie b join sesion sb using (id_sesion)
                         where sb.id_usuario = u and b.id_ejercicio = a.id_ejercicio
                           and (sb.fecha, b.id_serie) < (sa.fecha, a.id_serie))) as ok),
  dias as (select distinct fecha from mis),
  islas as (select fecha - (row_number() over (order by fecha))::int as grupo from dias),
  datos as (
      select (select count(*) from mis) as n_bloques,
             (select count(distinct id_sesion) from mis) as n_sesiones,
             (select coalesce(sum(volumen_kg), 0) / 10 from mis) as altitud,
             (select coalesce(max(c), 0) from (select count(*) c from islas group by grupo) x) as mejor_racha,
             (select ok from dentro) or exists (
                 select 1 from mis a where a.kg_max is not null and a.kg_max > (
                     select max(b.kg_max) from mis b where b.id_ejercicio = a.id_ejercicio
                       and (b.fecha, coalesce(b.hora_inicio, time '00:00'), b.id_sesion)
                         < (a.fecha, coalesce(a.hora_inicio, time '00:00'), a.id_sesion))) as supero_marca)
  select v.codigo from datos, lateral (values
      ('primera_serie',       n_bloques >= 1),
      ('primer_record',       supero_marca),
      ('racha_3',             mejor_racha >= 3),
      ('racha_7',             mejor_racha >= 7),
      ('sesiones_10',         n_sesiones >= 10),
      ('altitud_500',         altitud >= 500),
      ('altitud_2000',        altitud >= 2000),
      ('primer_objetivo',     exists (select 1 from objetivo where id_usuario = u)),
      ('primera_publicacion', exists (select 1 from publicacion where id_usuario = u)),
      ('primera_quedada',     exists (select 1 from participacion where id_usuario = u and estado <> 'cancelado')),
      ('primer_plan',         exists (select 1 from evaluacion where id_usuario = u))
  ) as v(codigo, cumplido)
  where v.cumplido
$$;
revoke all on function interno.logros_cumplidos(uuid) from public, anon, authenticated;


-- =====================================================================
-- Plan de entrenamiento y su evaluación (migración 011, integrada aquí para bases nuevas)
-- =====================================================================
-- 011 · Objetivos y plan de entrenamiento (hipertrofia, resistencia, explosividad) y su evaluación.
-- Solo AÑADE: dos tablas nuevas, una columna opcional en evento y ejercicios nuevos en el catálogo.
-- No borra ni modifica datos existentes.

-- 1) Plan elegido por el usuario. El contenido del plan (sesiones, series, RIR, descansos)
--    vive en el código (src/cima/planes.py); aquí se guarda qué plan sigue cada persona y desde cuándo.
create table public.plan_entreno (
    id_plan       bigint generated always as identity primary key,
    id_usuario    uuid not null references public.usuario on delete cascade,
    objetivo      text not null check (objetivo in ('hipertrofia','resistencia','explosividad')),
    nivel         text not null default 'intermedio'
                  check (nivel in ('principiante','intermedio','avanzado')),
    dias_semana   smallint[] not null
                  check (cardinality(dias_semana) between 2 and 4
                         and dias_semana <@ array[0,1,2,3,4,5,6]::smallint[]),   -- 0 = lunes … 6 = domingo
    fecha_inicio  date not null,
    semanas       smallint not null default 8 check (semanas between 4 and 16),
    activo        boolean not null default true,
    fecha_fin     date,
    motivo_fin    text,
    creado        timestamptz not null default now(),
    constraint plan_fin_coherente check (fecha_fin is null or fecha_fin >= fecha_inicio)
);
-- Un único plan activo por persona
create unique index plan_entreno_un_activo on public.plan_entreno (id_usuario) where activo;
create index on public.plan_entreno (id_usuario, fecha_inicio desc);

-- 2) Evaluaciones periódicas del plan: tests objetivos (jsonb: código → valor) y
--    respuestas subjetivas (¿mejoro?, ¿estoy cómodo?, fatiga, recuperación) + decisión.
create table public.evaluacion_plan (
    id_evaluacion_plan bigint generated always as identity primary key,
    id_plan       bigint not null references public.plan_entreno on delete cascade,
    fecha         date not null,
    tests         jsonb not null default '{}'::jsonb check (jsonb_typeof(tests) = 'object'),
    mejora        smallint check (mejora between 1 and 5),
    comodidad     smallint check (comodidad between 1 and 5),
    fatiga        smallint check (fatiga between 1 and 5),
    recuperacion  smallint check (recuperacion between 1 and 5),
    decision      text check (decision in ('mantener','ajustar','descargar','cambiar')),
    comentario    text,
    constraint evaluacion_plan_unica unique (id_plan, fecha)
);
create index on public.evaluacion_plan (id_plan, fecha);

-- 3) Los entrenos programados desde un plan quedan enlazados a él (para medir la adherencia)
alter table public.evento
    add column id_plan bigint references public.plan_entreno on delete set null;
create index on public.evento (id_plan) where id_plan is not null;

-- 4) Permisos: cada persona solo ve y cambia lo suyo
alter table public.plan_entreno enable row level security;
alter table public.evaluacion_plan enable row level security;

create policy plan_entreno_propio on public.plan_entreno for all to authenticated
    using (id_usuario = (select auth.uid()))
    with check (id_usuario = (select auth.uid()));

create policy evaluacion_plan_propia on public.evaluacion_plan for all to authenticated
    using (exists (select 1 from public.plan_entreno p
                   where p.id_plan = evaluacion_plan.id_plan and p.id_usuario = (select auth.uid())))
    with check (exists (select 1 from public.plan_entreno p
                        where p.id_plan = evaluacion_plan.id_plan and p.id_usuario = (select auth.uid())));

grant select, insert, update, delete on public.plan_entreno, public.evaluacion_plan to authenticated;
revoke all on public.plan_entreno, public.evaluacion_plan from anon;

-- Un evento solo puede enlazarse a un plan propio (además de a una sesión propia, como antes)
drop policy evento_propio on public.evento;
create policy evento_propio on public.evento for all to authenticated
    using (id_usuario = auth.uid())
    with check (id_usuario = auth.uid()
        and (id_sesion is null or exists (
            select 1 from public.sesion s where s.id_sesion = evento.id_sesion and s.id_usuario = auth.uid()))
        and (id_plan is null or exists (
            select 1 from public.plan_entreno p where p.id_plan = evento.id_plan and p.id_usuario = auth.uid())));

-- 5) Ejercicios de potencia y resistencia que usan los planes (datos generales del catálogo)
insert into public.ejercicio (nombre, grupo_muscular, material, nivel_dificultad) values
  ('Salto con contramovimiento',      'Pierna', 'Sin material',    'principiante'),
  ('Sentadilla con salto',            'Pierna', 'Sin material',    'intermedio'),
  ('Salto al cajón',                  'Pierna', 'Cajón',           'intermedio'),
  ('Salto horizontal',                'Pierna', 'Sin material',    'principiante'),
  ('Sprint',                          'Cardio', 'Sin material',    'intermedio'),
  ('Cargada de potencia',             'Espalda','Barra',           'avanzado'),
  ('Lanzamiento de balón medicinal',  'Pecho',  'Balón medicinal', 'principiante'),
  ('Flexiones',                       'Pecho',  'Sin material',    'principiante'),
  ('Flexiones pliométricas',          'Pecho',  'Sin material',    'intermedio'),
  ('Sentadilla goblet',               'Pierna', 'Mancuerna',       'principiante'),
  ('Press con mancuernas',            'Hombro', 'Mancuernas',      'principiante')
on conflict (nombre) do nothing;


-- =====================================================================
-- Logros con nombres sencillos (migración 012, integrada aquí para bases nuevas)
-- =====================================================================
-- 012 · Logros con nombres sencillos y sin la idea de la montaña (13/12/2026).
-- Solo cambia textos del catálogo de logros: los códigos no cambian, así que nadie pierde lo conseguido.
update public.logro l set nombre = v.nombre, descripcion = v.descripcion, condicion = v.condicion, icono = null
from (values
  ('primera_serie',       'Primera serie',        'Tu primera serie registrada.',             'Registrar 1 serie'),
  ('primer_record',       'Primer récord',        'Superaste tu marca en un ejercicio.',      'Levantar más kg que tu máximo anterior'),
  ('racha_3',             '3 días seguidos',      'Tres días seguidos entrenando.',           'Entrenar 3 días seguidos'),
  ('racha_7',             '7 días seguidos',      'Siete días seguidos entrenando.',          'Entrenar 7 días seguidos'),
  ('sesiones_10',         '10 sesiones',          'Diez sesiones completadas.',               'Completar 10 sesiones con series'),
  ('altitud_500',         '5.000 kg movidos',     'Has movido 5.000 kg en total.',            'Mover 5.000 kg en total (repeticiones × kg)'),
  ('altitud_2000',        '20.000 kg movidos',    'Has movido 20.000 kg en total.',           'Mover 20.000 kg en total (repeticiones × kg)'),
  ('primer_objetivo',     'Primer objetivo',      'Te pusiste tu primer objetivo.',           'Crear un objetivo en el calendario'),
  ('primera_publicacion', 'Primera publicación',  'Tu primera publicación en la comunidad.',  'Publicar en Comunidad'),
  ('primera_quedada',     'Primera quedada',      'Te apuntaste a entrenar en grupo.',        'Apuntarse a una quedada'),
  ('primer_plan',         'Evaluación de salud',  'Completaste tu evaluación de salud.',      'Hacer la evaluación en Nutrición y cuerpo')
) as v(codigo, nombre, descripcion, condicion)
where l.codigo = v.codigo;

commit;
