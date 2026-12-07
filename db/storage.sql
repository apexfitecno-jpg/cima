-- =====================================================================
--  CIMA · Bucket PRIVADO de Supabase Storage para fotos
--  Ejecutar en Supabase (SQL Editor) después de schema.sql.
--  Estructura de rutas: <id_usuario>/<carpeta>/<archivo>
--  Cada usuario solo puede leer y escribir dentro de su propia carpeta.
-- =====================================================================
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('privado', 'privado', false, 10 * 1024 * 1024,
        array['image/jpeg','image/png','image/webp'])
on conflict (id) do nothing;

create policy "privado: leer lo propio" on storage.objects for select to authenticated
    using (bucket_id = 'privado' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "privado: subir lo propio" on storage.objects for insert to authenticated
    with check (bucket_id = 'privado' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "privado: cambiar lo propio" on storage.objects for update to authenticated
    using (bucket_id = 'privado' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "privado: borrar lo propio" on storage.objects for delete to authenticated
    using (bucket_id = 'privado' and (storage.foldername(name))[1] = auth.uid()::text);

-- 3) Fotos de publicaciones: visibles para usuarios con sesión (el resto del bucket sigue privado)
create policy "privado: leer fotos publicadas" on storage.objects for select to authenticated
    using (bucket_id = 'privado'
           and exists (select 1 from public.publicacion p where p.foto = storage.objects.name));
