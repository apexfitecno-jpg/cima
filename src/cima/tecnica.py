"""Fichas de técnica de los ejercicios del catálogo: cómo se hacen, errores típicos y versión fácil.

Cada ficha indica el patrón de la ilustración animada (cima.figuras.PATRONES).
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True)
class Ficha:
    patron: str
    musculos: str
    pasos: tuple[str, ...]
    errores: tuple[str, ...]
    facil: str


F = Ficha
FICHAS: dict[str, Ficha] = {
    # ------------------------------------------------------------------ pierna
    "Sentadilla": F("sentadilla", "Cuádriceps, glúteos y aductores; la espalda y el abdomen estabilizan.", (
        "Coloca la barra sobre los trapecios (no sobre el cuello) y sácala del soporte con un paso atrás.",
        "Pies a la anchura de los hombros, puntas algo abiertas. Coge aire y aprieta el abdomen.",
        "Baja llevando la cadera atrás y abajo a la vez que las rodillas avanzan en la dirección de las puntas.",
        "Baja hasta que la cadera quede a la altura de las rodillas o algo por debajo, sin perder la espalda neutra.",
        "Sube empujando el suelo con todo el pie y suelta el aire al final."),
        ("Rodillas que se van hacia dentro al subir.", "Levantar los talones o cargar el peso en las puntas.",
         "Redondear la zona lumbar abajo del todo."),
        "Sentadilla goblet con una mancuerna o sentadilla a un banco sin peso."),
    "Sentadilla goblet": F("sentadilla_goblet", "Cuádriceps y glúteos; mucho trabajo de abdomen.", (
        "Sujeta una mancuerna o kettlebell pegada al pecho, con los codos hacia abajo.",
        "Pies algo más abiertos que la cadera y puntas ligeramente hacia fuera.",
        "Baja entre las piernas con el pecho alto; los codos pueden rozar el interior de las rodillas.",
        "Sube empujando con todo el pie hasta estirar la cadera."),
        ("Separar el peso del pecho.", "Dejar caer el pecho hacia delante."),
        "Hazla sin peso, bajando a un banco o cajón."),
    "Zancadas": F("zancada", "Cuádriceps y glúteos de la pierna adelantada; equilibrio.", (
        "De pie con una mancuerna en cada mano y el tronco recto.",
        "Da un paso largo hacia delante y baja la rodilla de atrás casi hasta el suelo.",
        "La rodilla de delante sigue la dirección del pie, sin hundirse hacia dentro.",
        "Empuja con el pie de delante para volver a la posición inicial y cambia de pierna."),
        ("Pasos demasiado cortos que cargan la rodilla.", "Inclinar el tronco hacia delante."),
        "Zancada estática sin peso, apoyándote en una pared o una barra para el equilibrio."),
    "Prensa": F("prensa", "Cuádriceps y glúteos.", (
        "Siéntate con la espalda y la cadera bien apoyadas en el respaldo.",
        "Pies en el centro de la plataforma, a la anchura de la cadera.",
        "Quita los seguros y baja la plataforma flexionando las rodillas hacia el pecho de forma controlada.",
        "Empuja hasta casi estirar las piernas, sin bloquear las rodillas."),
        ("Despegar la cadera del asiento al bajar demasiado.", "Bloquear las rodillas arriba del todo."),
        "Recorrido más corto y poca carga hasta dominar el movimiento."),
    "Peso muerto rumano": F("peso_muerto_rumano", "Isquiotibiales y glúteos; espalda baja como estabilizador.", (
        "De pie con la barra en las manos, a la anchura de los hombros, y rodillas un poco flexionadas.",
        "Lleva la cadera hacia atrás como si cerraras una puerta con el culo; la barra baja pegada a las piernas.",
        "Baja hasta notar estiramiento en la parte de atrás de los muslos (normalmente por debajo de la rodilla).",
        "Vuelve empujando la cadera hacia delante y aprieta los glúteos arriba."),
        ("Redondear la espalda para bajar más.", "Doblar mucho las rodillas (se convierte en una sentadilla).",
         "Separar la barra de las piernas."),
        "Hazlo con dos mancuernas o con un palo para aprender el gesto de bisagra de cadera."),
    "Peso muerto": F("peso_muerto", "Glúteos, isquiotibiales, espalda y agarre: casi todo el cuerpo.", (
        "Barra sobre la mitad del pie, pies a la anchura de la cadera.",
        "Agarra la barra justo por fuera de las piernas, baja la cadera hasta que las tibias toquen la barra.",
        "Saca el pecho, aprieta la espalda (como si guardaras naranjas en las axilas) y coge aire.",
        "Empuja el suelo con las piernas y, cuando la barra pase las rodillas, lleva la cadera hacia delante.",
        "Baja deshaciendo el gesto: primero la cadera atrás y luego las rodillas."),
        ("Tirar con la espalda redondeada.", "Que la cadera suba antes que los hombros.",
         "Hiperextender la espalda arriba."),
        "Peso muerto con kettlebell entre los pies o con la barra elevada sobre unos discos."),
    "Hip thrust": F("hip_thrust", "Glúteos; también isquiotibiales.", (
        "Apoya la parte alta de la espalda en el borde de un banco, barra sobre la cadera (con almohadilla).",
        "Pies a la anchura de la cadera y tibias verticales cuando la cadera está arriba.",
        "Sube la cadera hasta que el tronco y los muslos queden en línea, con la barbilla hacia el pecho.",
        "Aguanta un segundo apretando los glúteos y baja controlando."),
        ("Arquear la zona lumbar en lugar de extender la cadera.", "Pies demasiado lejos o demasiado cerca."),
        "Puente de glúteos en el suelo, sin peso."),
    "Curl femoral": F("curl_femoral", "Isquiotibiales.", (
        "Túmbate boca abajo en la máquina con el rodillo justo encima de los talones.",
        "Rodillas alineadas con el eje de la máquina y cadera pegada al banco.",
        "Flexiona las rodillas llevando los talones hacia los glúteos.",
        "Baja despacio hasta casi estirar las piernas."),
        ("Levantar la cadera del banco.", "Bajar de golpe."),
        "Menos carga y recorrido completo; o curl femoral con fitball."),
    "Extensión de cuádriceps": F("extension_cuadriceps", "Cuádriceps.", (
        "Siéntate con la espalda apoyada y la rodilla alineada con el eje de la máquina.",
        "El rodillo va sobre los tobillos, por delante.",
        "Estira las rodillas hasta tener las piernas rectas y aprieta un segundo.",
        "Baja controlando, sin dejar caer el peso."),
        ("Dar impulso con el cuerpo.", "Hacer medio recorrido."),
        "Carga ligera y ritmo lento."),
    "Gemelos de pie": F("gemelos", "Gemelos y sóleo.", (
        "De pie con la parte delantera del pie sobre un escalón y los talones en el aire.",
        "Baja los talones hasta notar estiramiento.",
        "Sube todo lo posible poniéndote de puntillas y aguanta un segundo arriba.",
        "Baja despacio."),
        ("Rebotar abajo.", "Doblar las rodillas para ayudarte."),
        "Hazlo en el suelo, sin escalón, apoyándote en la pared."),
    # ------------------------------------------------------------------ pecho
    "Press banca": F("press_banca", "Pectoral, hombro anterior y tríceps.", (
        "Túmbate con los ojos debajo de la barra y los pies firmes en el suelo.",
        "Junta las escápulas y bájalas (como metiéndolas en los bolsillos de atrás); agarre algo más ancho que los hombros.",
        "Baja la barra controlada hasta la parte baja del pecho, con los codos a unos 45–70° del cuerpo.",
        "Empuja hacia arriba y un poco hacia la cara hasta estirar los brazos."),
        ("Rebotar la barra en el pecho.", "Abrir los codos a 90° (carga el hombro).",
         "Levantar la cadera del banco."),
        "Flexiones o press con mancuernas en el suelo. Usa siempre un compañero o seguros con barra."),
    "Press inclinado": F("press_inclinado", "Parte alta del pectoral y hombro anterior.", (
        "Banco inclinado a 30–45°. Escápulas juntas y pies en el suelo.",
        "Baja la barra o las mancuernas hasta la parte alta del pecho.",
        "Empuja hasta estirar los brazos sin bloquear de golpe."),
        ("Inclinar demasiado el banco (pasa a ser un press de hombro).", "Despegar la espalda."),
        "Con mancuernas ligeras, que permiten un recorrido más natural."),
    "Aperturas con mancuernas": F("aperturas", "Pectoral.", (
        "Tumbado en el banco con las mancuernas arriba y los codos ligeramente flexionados.",
        "Abre los brazos en arco hasta notar estiramiento en el pecho, sin cambiar el ángulo del codo.",
        "Cierra el arco hasta juntar las mancuernas sobre el pecho."),
        ("Bajar demasiado y forzar el hombro.", "Convertirlo en un press doblando y estirando los codos."),
        "Cruces en polea, que mantienen la tensión y son más fáciles de controlar."),
    "Cruces en polea": F("aperturas", "Pectoral.", (
        "De pie entre las dos poleas, un paso adelante y tronco algo inclinado.",
        "Codos ligeramente flexionados y fijos durante todo el ejercicio.",
        "Junta las manos delante del pecho en arco y vuelve despacio hasta notar estiramiento."),
        ("Mover los codos (se convierte en un press).", "Encoger los hombros."),
        "Una sola polea, un brazo cada vez."),
    "Fondos en paralelas": F("fondos_paralelas", "Pectoral inferior, tríceps y hombro anterior.", (
        "Sujétate en las paralelas con los brazos estirados y los hombros lejos de las orejas.",
        "Inclina un poco el tronco hacia delante y baja doblando los codos.",
        "Baja hasta que los hombros queden a la altura de los codos aproximadamente.",
        "Empuja hasta estirar los brazos."),
        ("Bajar demasiado si te molesta el hombro.", "Dejar que los hombros suban hacia las orejas."),
        "Fondos asistidos con banda o en máquina, o fondos en banco."),
    "Flexiones": F("flexiones", "Pectoral, tríceps, hombro y abdomen.", (
        "Manos en el suelo algo más abiertas que los hombros y cuerpo recto de la cabeza a los talones.",
        "Aprieta glúteos y abdomen para que la cadera no caiga.",
        "Baja el pecho hasta casi tocar el suelo con los codos a unos 45° del cuerpo.",
        "Empuja hasta estirar los brazos."),
        ("Cadera hundida o demasiado alta.", "Medio recorrido.", "Codos abiertos en cruz."),
        "Flexiones con las manos en un banco o con las rodillas apoyadas."),
    "Flexiones pliométricas": F("flexiones", "Pectoral y tríceps con énfasis en la potencia.", (
        "Posición de flexión con el cuerpo recto.",
        "Baja controlado y empuja lo más rápido posible para que las manos se despeguen del suelo.",
        "Aterriza con los codos algo flexionados y enlaza la siguiente repetición."),
        ("Perder la línea del cuerpo.", "Aterrizar con los brazos rígidos."),
        "Flexiones explosivas con las manos en un banco."),
    "Lanzamiento de balón medicinal": F("lanzamiento", "Pectoral, tríceps y hombros con potencia; todo el cuerpo.", (
        "De pie frente a una pared, balón de 3–5 kg a la altura del pecho.",
        "Flexiona un poco las rodillas y lanza el balón empujando con los brazos lo más rápido posible.",
        "Recoge el balón al rebote y repite. Cada lanzamiento, a máxima intención."),
        ("Lanzar con poca intención (deja de ser potencia).", "Usar un balón demasiado pesado."),
        "Balón de 2–3 kg y menos repeticiones."),
    # ------------------------------------------------------------------ espalda
    "Dominadas": F("dominada", "Dorsal ancho, bíceps y parte media de la espalda.", (
        "Agarra la barra con las palmas hacia delante, algo más abierto que los hombros.",
        "Desde brazos estirados, baja los hombros y tira de los codos hacia los bolsillos.",
        "Sube hasta que la barbilla pase la barra.",
        "Baja controlando hasta estirar los brazos."),
        ("Balancear el cuerpo.", "Medio recorrido.", "Subir los hombros hacia las orejas."),
        "Dominadas con banda elástica, en máquina asistida o jalón al pecho."),
    "Jalón al pecho": F("jalon", "Dorsal ancho y bíceps.", (
        "Siéntate con los muslos bajo los rodillos y agarra la barra algo más ancho que los hombros.",
        "Inclina un poco el tronco hacia atrás y saca el pecho.",
        "Tira de la barra hacia la parte alta del pecho llevando los codos hacia abajo y atrás.",
        "Sube controlando hasta estirar los brazos."),
        ("Tirar con el cuerpo echándote muy atrás.", "Llevar la barra detrás de la nuca."),
        "Menos peso y una pausa de un segundo abajo."),
    "Remo con barra": F("remo_barra", "Dorsal, parte media de la espalda y bíceps.", (
        "Con la barra en las manos, inclina el tronco a unos 45° con la espalda neutra y rodillas flexionadas.",
        "Tira de la barra hacia el ombligo llevando los codos hacia atrás.",
        "Junta las escápulas arriba y baja controlando."),
        ("Redondear la espalda.", "Incorporarte para dar impulso."),
        "Remo con mancuerna apoyando una mano y una rodilla en un banco."),
    "Remo en polea": F("remo_polea", "Parte media de la espalda, dorsal y bíceps.", (
        "Sentado con los pies apoyados y las rodillas algo flexionadas, espalda recta.",
        "Tira del agarre hacia el abdomen llevando los codos atrás y juntando las escápulas.",
        "Estira los brazos despacio sin dejar que la espalda se redondee."),
        ("Balancear el tronco adelante y atrás.", "Encoger los hombros."),
        "Menos carga y pausa de un segundo con las escápulas juntas."),
    "Remo en máquina": F("remo_maquina", "Ejercicio cardiovascular: piernas, espalda y brazos.", (
        "Pies sujetos y agarre con los brazos estirados.",
        "Empuja primero con las piernas, después inclina un poco el tronco atrás y por último tira con los brazos.",
        "Vuelve en orden inverso: brazos, tronco y piernas."),
        ("Tirar con los brazos antes de empujar con las piernas.", "Encorvar la espalda."),
        "Ritmo suave (18–22 paladas por minuto) centrado en la técnica."),
    "Cargada de potencia": F("cargada", "Todo el cuerpo: piernas, cadera, espalda y hombros, con potencia.", (
        "Posición de peso muerto con la barra sobre la mitad del pie y agarre a la anchura de los hombros.",
        "Despega la barra con las piernas, manteniendo la espalda firme.",
        "Al pasar las rodillas, extiende con fuerza tobillos, rodillas y cadera (salto).",
        "Mete los codos rápido por debajo de la barra y recíbela sobre los hombros con las rodillas flexionadas."),
        ("Tirar con los brazos antes de extender la cadera.", "Recibir la barra con los codos bajos."),
        "Aprende primero con un palo o la barra vacía; alternativa: kettlebell swing."),
    "Kettlebell swing": F("kettlebell_swing", "Glúteos e isquiotibiales con potencia; abdomen.", (
        "Pies algo más abiertos que la cadera y kettlebell un poco por delante.",
        "Llévala entre las piernas con un gesto de bisagra de cadera (espalda recta).",
        "Extiende la cadera con fuerza: la kettlebell sube por inercia hasta la altura del pecho.",
        "Deja que caiga y vuelve a llevar la cadera atrás."),
        ("Hacer una sentadilla en lugar de una bisagra.", "Subirla con los brazos."),
        "Kettlebell ligera y swing hasta la altura de la cadera."),
    # ------------------------------------------------------------------ hombro
    "Press militar": F("press_militar", "Hombro (deltoides) y tríceps.", (
        "De pie, barra sobre la parte alta del pecho y agarre algo más ancho que los hombros.",
        "Aprieta glúteos y abdomen para no arquear la espalda.",
        "Empuja la barra hacia arriba apartando la cara; cuando pase la frente, mete la cabeza debajo.",
        "Termina con los brazos estirados y la barra sobre la mitad del pie, y baja controlando."),
        ("Arquear mucho la zona lumbar.", "Empujar la barra hacia delante en lugar de hacia arriba."),
        "Press con mancuernas sentado."),
    "Press con mancuernas": F("press_mancuernas", "Hombro (deltoides) y tríceps.", (
        "Sentado con la espalda apoyada y las mancuernas a la altura de los hombros.",
        "Empuja hacia arriba hasta casi juntar las mancuernas.",
        "Baja controlando hasta la altura de las orejas."),
        ("Arquear la espalda.", "Bajar demasiado rápido."),
        "Mancuernas ligeras, un brazo cada vez."),
    "Elevaciones laterales": F("elevaciones_laterales", "Deltoides lateral (anchura de hombros).", (
        "De pie con una mancuerna en cada mano y los codos ligeramente flexionados.",
        "Eleva los brazos hacia los lados hasta la altura de los hombros, guiando con los codos.",
        "Baja despacio sin dejar que las mancuernas choquen."),
        ("Dar impulso con el cuerpo.", "Subir los hombros hacia las orejas.", "Usar demasiado peso."),
        "Mancuernas muy ligeras o una banda elástica."),
    "Pájaros": F("pajaros", "Deltoides posterior y parte alta de la espalda.", (
        "Inclina el tronco casi horizontal con la espalda recta y mancuernas colgando.",
        "Abre los brazos hacia los lados con los codos algo flexionados.",
        "Junta las escápulas arriba y baja despacio."),
        ("Levantar el tronco para ayudarte.", "Usar demasiado peso."),
        "Sentado en el borde de un banco con el pecho sobre los muslos."),
    "Face pull": F("face_pull", "Deltoides posterior y músculos de la escápula; salud del hombro.", (
        "Polea a la altura de la cara con cuerda.",
        "Tira de la cuerda hacia la frente separando las manos y llevando los codos hacia fuera y atrás.",
        "Termina con las manos a los lados de la cabeza y vuelve despacio."),
        ("Tirar con la espalda echándote atrás.", "Codos por debajo de las manos al final."),
        "Banda elástica atada a la altura de la cara."),
    "Encogimientos": F("encogimientos", "Trapecio superior.", (
        "De pie con mancuernas o barra y los brazos estirados.",
        "Sube los hombros hacia las orejas en vertical.",
        "Aguanta un segundo y baja despacio."),
        ("Girar los hombros en círculos.", "Doblar los codos."),
        "Menos peso y pausa arriba."),
    # ------------------------------------------------------------------ brazo
    "Curl de bíceps": F("curl", "Bíceps.", (
        "De pie con una mancuerna en cada mano, palmas hacia delante y codos pegados al cuerpo.",
        "Flexiona los codos subiendo las mancuernas sin mover los codos.",
        "Baja despacio hasta estirar los brazos."),
        ("Balancear el cuerpo.", "Separar los codos del tronco."),
        "Un brazo cada vez, sentado."),
    "Curl con barra": F("curl_barra", "Bíceps.", (
        "De pie, barra con las palmas hacia delante a la anchura de los hombros.",
        "Sube la barra flexionando los codos, que se quedan quietos a los lados.",
        "Baja controlando."),
        ("Echar el cuerpo atrás.", "Medio recorrido."), "Barra Z o mancuernas ligeras."),
    "Curl martillo": F("curl", "Bíceps y braquial; antebrazo.", (
        "Mancuernas con las palmas mirándose entre sí (agarre neutro).",
        "Sube sin girar las muñecas y con los codos pegados al cuerpo.",
        "Baja despacio."),
        ("Balancear.", "Girar las muñecas."), "Un brazo cada vez."),
    "Curl predicador": F("curl_predicador", "Bíceps.", (
        "Brazos apoyados en el banco Scott con las axilas en el borde.",
        "Sube la barra flexionando los codos sin despegar los brazos del apoyo.",
        "Baja despacio casi hasta estirar los brazos."),
        ("Estirar de golpe abajo (carga el codo).", "Levantar los brazos del apoyo."), "Con una mancuerna, un brazo."),
    "Extensión de tríceps": F("extension_triceps", "Tríceps.", (
        "Frente a la polea alta, codos pegados al cuerpo.",
        "Empuja hacia abajo hasta estirar los brazos.",
        "Sube controlando hasta que los antebrazos queden algo por encima de la horizontal."),
        ("Mover los codos.", "Inclinarte sobre la polea."), "Banda elástica."),
    "Press francés": F("press_frances", "Tríceps.", (
        "Tumbado en un banco con la barra sobre la frente y los brazos casi verticales.",
        "Baja la barra flexionando solo los codos hacia la frente o detrás de la cabeza.",
        "Estira los codos para volver arriba."),
        ("Abrir los codos.", "Mover los hombros."), "Con mancuernas, que son más cómodas para el codo."),
    "Fondos en banco": F("fondos_banco", "Tríceps.", (
        "Manos en el borde de un banco detrás de ti y piernas estiradas o flexionadas delante.",
        "Baja doblando los codos hacia atrás hasta unos 90°.",
        "Empuja hasta estirar los brazos."),
        ("Bajar demasiado (molestias en el hombro).", "Alejar la espalda del banco."),
        "Con las rodillas flexionadas y los pies cerca."),
    # ------------------------------------------------------------------ core
    "Plancha": F("plancha", "Abdomen y todo el tronco (isométrico).", (
        "Apoya los antebrazos con los codos bajo los hombros.",
        "Cuerpo recto de la cabeza a los talones; aprieta glúteos y abdomen.",
        "Respira con normalidad y mantén la postura el tiempo indicado."),
        ("Cadera caída.", "Cadera demasiado alta.", "Aguantar la respiración."), "Plancha con las rodillas apoyadas."),
    "Plancha lastrada": F("plancha", "Abdomen y tronco con carga extra.", (
        "Igual que la plancha, con un disco sobre la parte alta de la espalda (que te lo coloque alguien).",
        "Cuerpo recto y abdomen apretado durante todo el tiempo."),
        ("Que el disco haga caer la cadera.",), "Plancha normal más tiempo."),
    "Crunch en polea": F("crunch_polea", "Recto abdominal.", (
        "De rodillas frente a la polea alta, cuerda a los lados de la cabeza.",
        "Flexiona el tronco llevando los codos hacia los muslos (enrollando la columna).",
        "Vuelve despacio sin dejar que la polea tire de ti."),
        ("Tirar con los brazos.", "Mover la cadera en lugar del tronco."), "Crunch en el suelo."),
    "Elevación de piernas": F("elevacion_piernas", "Abdomen y flexores de cadera.", (
        "Cuélgate de la barra con los brazos estirados.",
        "Sube las piernas estiradas (o con las rodillas dobladas) hasta la horizontal sin balancearte.",
        "Baja despacio."),
        ("Balancearse.", "Bajar de golpe."), "Elevación de rodillas colgado o tumbado en el suelo."),
    "Rueda abdominal": F("rueda", "Abdomen (antiextensión) y hombros.", (
        "De rodillas con la rueda delante de ti y los brazos estirados.",
        "Rueda hacia delante manteniendo el abdomen apretado y la espalda sin arquear.",
        "Llega hasta donde controles y vuelve tirando con el abdomen."),
        ("Hundir la zona lumbar.", "Ir más lejos de lo que puedes controlar."),
        "Recorrido corto, o rodando hacia una pared que te frene."),
    "Russian twist": F("russian_twist", "Oblicuos y abdomen.", (
        "Sentado con las rodillas flexionadas y el tronco algo inclinado atrás, espalda recta.",
        "Gira el tronco a un lado llevando el peso junto a la cadera, y luego al otro.",
        "Movimiento controlado; los pies pueden quedarse en el suelo."),
        ("Mover solo los brazos sin girar el tronco.", "Redondear la espalda."), "Sin peso y con los pies apoyados."),
    # ------------------------------------------------------------------ potencia y cardio
    "Salto con contramovimiento": F("salto_vertical", "Piernas y glúteos con potencia.", (
        "De pie, pies a la anchura de la cadera.",
        "Baja rápido flexionando cadera y rodillas mientras llevas los brazos atrás.",
        "Sin pausa, salta lo más alto posible lanzando los brazos arriba.",
        "Aterriza suave sobre la parte delantera del pie, con rodillas flexionadas y alineadas."),
        ("Aterrizar con las piernas rígidas.", "Rodillas hacia dentro al caer."),
        "Primero practica solo el aterrizaje desde un pequeño salto."),
    "Sentadilla con salto": F("sentadilla_salto", "Piernas y glúteos con potencia.", (
        "Baja a media sentadilla con el pecho alto.",
        "Salta lo más alto posible extendiendo tobillos, rodillas y cadera.",
        "Aterriza suave y recupera la postura antes del siguiente salto."),
        ("Encadenar saltos sin controlar el aterrizaje.", "Usar demasiado peso."),
        "Sin carga y con una pausa entre saltos."),
    "Salto al cajón": F("salto_cajon", "Piernas con potencia; aterrizaje controlado.", (
        "De pie frente a un cajón estable, a un paso de distancia.",
        "Contramovimiento rápido con los brazos atrás y salta hacia arriba y adelante.",
        "Aterriza en el cajón con los dos pies a la vez, en sentadilla suave.",
        "Ponte de pie y baja andando (no saltando)."),
        ("Elegir un cajón demasiado alto.", "Bajar saltando (sobrecarga los tendones)."),
        "Cajón bajo (30–40 cm)."),
    "Salto horizontal": F("salto_horizontal", "Piernas y cadera con potencia.", (
        "Pies juntos detrás de una línea.",
        "Lleva los brazos atrás y flexiona cadera y rodillas.",
        "Salta lo más lejos posible lanzando los brazos adelante.",
        "Aterriza con los dos pies y aguanta 2 segundos sin perder el equilibrio."),
        ("Caer hacia atrás.", "Aterrizar con las rodillas rígidas."), "Saltos cortos centrados en el aterrizaje."),
    "Sprint": F("sprint", "Piernas, glúteos y velocidad.", (
        "Calienta bien antes (trote, movilidad y 2–3 aceleraciones progresivas).",
        "Sal con el cuerpo inclinado hacia delante y empuja el suelo con fuerza.",
        "Brazos a 90° moviéndose desde el hombro; rodillas altas.",
        "Descansa completo entre series para que cada sprint sea a máxima velocidad."),
        ("Sprintar sin calentar.", "Hacer series con poco descanso (deja de ser velocidad)."),
        "Aceleraciones al 80 % sobre 10–15 m."),
    "Burpees": F("burpee", "Todo el cuerpo; acondicionamiento.", (
        "De pie, baja a cuclillas y apoya las manos en el suelo.",
        "Lleva los pies atrás hasta la posición de flexión.",
        "Vuelve los pies a las manos y salta arriba con los brazos estirados."),
        ("Cadera hundida en la plancha.", "Aterrizar con las piernas rígidas."),
        "Sin salto y sin flexión, llevando los pies atrás de uno en uno."),
    "Bicicleta": F("bicicleta", "Ejercicio cardiovascular; piernas.", (
        "Ajusta el sillín: con el pedal abajo, la rodilla queda ligeramente flexionada.",
        "Espalda relajada y pedaleo redondo y constante.",
        "Regula la resistencia para poder mantener el ritmo indicado."),
        ("Sillín muy bajo (carga la rodilla).", "Balancear la cadera."), "Resistencia baja y ritmo cómodo."),
    "Cinta de correr": F("cinta", "Ejercicio cardiovascular; piernas.", (
        "Empieza caminando y sube la velocidad poco a poco.",
        "Mira al frente, pasos cortos y apoyo bajo la cadera.",
        "No te agarres a las barras salvo para equilibrarte."),
        ("Agarrarse todo el rato.", "Zancadas demasiado largas."), "Caminar rápido con algo de inclinación."),
}


def ficha(nombre: str) -> Ficha | None:
    return FICHAS.get(nombre)


def enlace_video(nombre: str) -> str:
    """Búsqueda en YouTube de vídeos de técnica del ejercicio (en español)."""
    return "https://www.youtube.com/results?search_query=" + quote(f"{nombre} técnica correcta")
