-- Catálogo inicial de ejercicios básicos (datos generales, no personales).
-- Se puede ejecutar varias veces: no duplica.
insert into public.ejercicio (nombre, grupo_muscular, material, nivel_dificultad) values
  ('Press banca',            'Pecho',     'Barra',        'intermedio'),
  ('Sentadilla',             'Piernas',   'Barra',        'intermedio'),
  ('Peso muerto',            'Espalda',   'Barra',        'avanzado'),
  ('Press militar',          'Hombros',   'Barra',        'intermedio'),
  ('Dominadas',              'Espalda',   'Barra fija',   'intermedio'),
  ('Remo con barra',         'Espalda',   'Barra',        'intermedio'),
  ('Fondos en paralelas',    'Pecho',     'Paralelas',    'intermedio'),
  ('Curl de bíceps',         'Brazos',    'Mancuernas',   'principiante'),
  ('Extensión de tríceps',   'Brazos',    'Polea',        'principiante'),
  ('Zancadas',               'Piernas',   'Mancuernas',   'principiante'),
  ('Hip thrust',             'Glúteos',   'Barra',        'intermedio'),
  ('Plancha',                'Core',      'Sin material', 'principiante')
on conflict (nombre) do nothing;
