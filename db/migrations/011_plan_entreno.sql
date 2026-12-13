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
