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
