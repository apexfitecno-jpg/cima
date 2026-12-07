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
