-- 1) Evaluación: sexo y edad usados en la fórmula de calorías (decisión del usuario, 07/12/2026).
--    Se guardan en cada evaluación (foto del momento); no se muestran a otros usuarios.
alter table public.evaluacion
    add column sexo text check (sexo in ('hombre', 'mujer')),
    add column edad smallint check (edad between 10 and 100);

-- 2) Catálogo: grupos musculares con los nombres del prototipo y ejercicios nuevos.
--    No se renombra ni borra ningún ejercicio existente (hay series que los usan).
update public.ejercicio set grupo_muscular = case grupo_muscular
    when 'Piernas' then 'Pierna' when 'Glúteos' then 'Pierna'
    when 'Hombros' then 'Hombro' when 'Brazos' then 'Brazo'
    else grupo_muscular end;

insert into public.ejercicio (nombre, grupo_muscular) values
  ('Press inclinado','Pecho'), ('Aperturas con mancuernas','Pecho'), ('Cruces en polea','Pecho'),
  ('Jalón al pecho','Espalda'), ('Remo en polea','Espalda'),
  ('Prensa','Pierna'), ('Peso muerto rumano','Pierna'), ('Curl femoral','Pierna'),
  ('Extensión de cuádriceps','Pierna'), ('Gemelos de pie','Pierna'),
  ('Elevaciones laterales','Hombro'), ('Pájaros','Hombro'), ('Face pull','Hombro'), ('Encogimientos','Hombro'),
  ('Curl con barra','Brazo'), ('Curl martillo','Brazo'), ('Curl predicador','Brazo'), ('Press francés','Brazo'),
  ('Fondos en banco','Brazo'),
  ('Plancha lastrada','Core'), ('Crunch en polea','Core'), ('Elevación de piernas','Core'),
  ('Rueda abdominal','Core'), ('Russian twist','Core'),
  ('Remo en máquina','Cardio'), ('Cinta de correr','Cardio'), ('Bicicleta','Cardio'),
  ('Kettlebell swing','Cardio'), ('Burpees','Cardio')
on conflict (nombre) do nothing;
