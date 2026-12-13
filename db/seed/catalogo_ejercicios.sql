-- Catálogo inicial de ejercicios básicos (datos generales, no personales).
-- Se puede ejecutar varias veces: no duplica.
insert into public.ejercicio (nombre, grupo_muscular, material, nivel_dificultad) values
  ('Press banca',            'Pecho',     'Barra',        'intermedio'),
  ('Sentadilla',             'Pierna',   'Barra',        'intermedio'),
  ('Peso muerto',            'Espalda',   'Barra',        'avanzado'),
  ('Press militar',          'Hombro',   'Barra',        'intermedio'),
  ('Dominadas',              'Espalda',   'Barra fija',   'intermedio'),
  ('Remo con barra',         'Espalda',   'Barra',        'intermedio'),
  ('Fondos en paralelas',    'Pecho',     'Paralelas',    'intermedio'),
  ('Curl de bíceps',         'Brazo',    'Mancuernas',   'principiante'),
  ('Extensión de tríceps',   'Brazo',    'Polea',        'principiante'),
  ('Zancadas',               'Pierna',   'Mancuernas',   'principiante'),
  ('Hip thrust',             'Pierna',   'Barra',        'intermedio'),
  ('Plancha',                'Core',      'Sin material', 'principiante')
on conflict (nombre) do nothing;

-- Ampliación con los ejercicios del prototipo (07/12/2026)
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

-- Ejercicios de potencia y resistencia que usan los planes de entrenamiento (migración 011)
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
