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

-- 3) Fotos de publicaciones: visibles para usuarios con sesión (el resto del bucket sigue privado)
create policy "privado: leer fotos publicadas" on storage.objects for select to authenticated
    using (bucket_id = 'privado'
           and exists (select 1 from public.publicacion p where p.foto = storage.objects.name));
