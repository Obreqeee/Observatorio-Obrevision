"""El cerebro de Quibar: de una pregunta a una respuesta.

Recorrido de cada turno:
  1. Intención (nlu/intencion.py): ruido, social, navegación ("otra", "la anterior"), sí/no, corrección...
     Lo social se responde sin el modelo y no altera la memoria de la conversación.
  2. Ave y tema: de la pregunta o de la memoria (memoria.py) si es un seguimiento ("¿y qué come?").
  3. Recuperación por tema (recuperacion/documentos.py): solo trozos que tratan lo preguntado.
  4. Redacción con el modelo (generacion/prompts.py) y validación (generacion/validacion.py).
     Si falla, un reintento con la corrección; si vuelve a fallar, frases exactas de las fuentes.
  5. Sin información suficiente: se dice con honestidad y se ofrece lo que sí se sabe.
La ficha (foto) del ave se muestra solo cuando corresponde: ave nueva, pedida o al azar.
"""
from __future__ import annotations

import logging
import random
import re
import time
from dataclasses import asdict, dataclass, field

from generacion import llm, plantillas as P, prompts as PR
from generacion.validacion import evaluar, limpiar, validar  # noqa: F401  (validar: compatibilidad)
from memoria import Memoria
from nlu import temas as T
from nlu.especies import Resolutor
from nlu.intencion import detectar, Intencion
from nlu.normalizar import normalizar
from recuperacion.bm25 import terminos
from recuperacion.documentos import Conocimiento, PRESUPUESTO, expandir
from recuperacion import base_asistente
from recuperacion.fichas import Fichas

log = logging.getLogger('obv.respuestas')
Contexto = Memoria                    # nombre antiguo, lo usan el orquestador y la evaluación

_LUGAR = re.compile(r'\b(angostura|embalse|observatorio|humedal(es)?|biobio|colbun|represa|refugio|este lugar|aqui|la zona|el rio)\b')
_ORACIONES = re.compile(r'(?<=[.!?…])\s+')
REINTENTO_MAX_S = 8.0     # con Qwen real, dos intentos lentos sumaban 25-47 s
_TILDES = {'condor': 'cóndor', 'pinguino': 'pingüino', 'aguila': 'águila', 'halcon': 'halcón', 'buho': 'búho',
           'colibri': 'colibrí', 'leon': 'león', 'delfin': 'delfín', 'gorrion': 'gorrión', 'cernicalo': 'cernícalo'}
def _claves_campo(campo: str, e: dict) -> list[str] | None:
    """Para preguntas cuya respuesta es un dato corto de la ficha, palabras que la respuesta debe incluir."""
    valor = (e or {}).get(campo) or ''
    if campo == 'estado_conservacion' and valor:
        m = re.search(r'\((\w+)\)', valor)                     # "Preocupación Menor (LC)" -> LC o el nombre
        return [x for x in (m.group(1) if m else '', valor.split('(')[0].strip()) if x]
    if campo == 'actividad' and valor:
        return {'nocturna': ['noct', 'noche'], 'diurna': ['diurn', 'dia'], 'crepuscular': ['crepus', 'atardecer', 'amanecer']}.get(valor)
    return None


# Elogios de relleno al inicio ("¡Qué buena pregunta!"): con el ejemplo del prompt Qwen los repetía en casi todo.
_RELLENO_INICIO = re.compile(r'^\s*¡(qué|que) (buena|excelente|gran|linda) pregunta!\s*|^\s*¡tiene una (excelente|buena) pregunta!\s*'
                             r'|^\s*¡es genial que (hayas|me hayas) preguntado[^!]*!\s*|^\s*¡tengo un dato curioso para ti!\s*'
                             r'|^\s*¡mira qué interesante!\s*', re.I)


def sin_relleno(texto: str, curiosidad: bool, mem) -> str:
    """Quita el elogio inicial salvo, a veces, en datos curiosos (y nunca dos turnos seguidos)."""
    m = _RELLENO_INICIO.match(texto or '')
    if not m:
        return texto
    if curiosidad and not getattr(mem, '_relleno_reciente', False):
        mem._relleno_reciente = True
        return texto
    mem._relleno_reciente = False
    resto = texto[m.end():]
    return resto[:1].upper() + resto[1:]


_INTERROGATIVA = re.compile(r'\b(que|como|donde|cuando|cual|cuales|cuanto|cuanta|cuantos|cuantas|quien|por que|porque|para que)\b')
_GENERICOS_SI_NO = set(terminos('es esta estan son ser tiene tienen hay puede pueden algo alguna alguno verdad cierto '
                                'realmente tambien suele siempre nunca mucho muy aqui ave aves pajaro embalse angostura '
                                'otras otros otra otro demas gente personas'))
_LOS_DOS = re.compile(r'\b(los|las) dos\b|\bambos\b|\bambas\b|\bentre ellos\b|\bentre ellas\b')
_COMUNES = re.compile(r'\b(mas )?(comun|comunes|frecuente|frecuentes|abundante|abundantes)\b|\bfaciles? de ver\b|\bmas se ven?\b|\bse ven? mas\b')
_POR_QUE_SOLO = re.compile(r'^(y )?(por que|porque)( (sera|lo dices))?$')
_FOTO = re.compile(r'\b(foto|fotos|fotografia|imagen|imagenes)\b|\bquiero ver(la|lo)?\b|\bmuestra(me)? (la|una|su)\b')
_PIDE_IMAGEN = re.compile(r'\b(muestra|muestrame|mostrar|ensename|foto|fotografia|imagen|dibujo|como es|como se ve|quiero ver)\b')
_SI_EXPLICITO = re.compile(r'^(si+|sip|claro|dale|obvio|por supuesto|de una|porfa|por favor|cuentame|sigue|quiero|me gustaria)\b')


@dataclass
class Respuesta:
    texto: str
    tipo: str                          # especie | tema | ambigua | sin_datos | dialogo
    ruta: str = ''                     # plantilla | generado | extracto | dialogo | abstencion | aclaracion | cancelado
    especies: list[int] = field(default_factory=list)
    campo: str = ''
    imagen: str = ''
    origen: str = ''                   # "Ficha #006 del catálogo", título del documento...
    opciones: list[dict] = field(default_factory=list)   # aclaraciones: [{id, nombre}]
    ms: int = 0
    motivo: str = ''                   # diagnóstico (validación, ruta...)
    ficha: bool = False                # mostrar la tarjeta con foto del ave
    oferta: dict | None = None         # lo que Quibar ofreció y espera un "sí"/"no"
    temas: list[str] = field(default_factory=list)

    def dict(self):
        return asdict(self)


class Cerebro:
    def __init__(self):
        self.fichas = Fichas()
        self.documentos_bd: list[dict] | None = None     # información de ObreGestor (None = archivos locales)
        self.reglas: list = []                            # instrucciones con respuesta fija escritas en ObreGestor
        self.aplicar_base(base_asistente.leer_copia(), recargar=False)
        self.recargar()
        self._azar = random.Random()

    def aplicar_base(self, datos: dict | None, recargar: bool = True):
        """Información y comportamiento administrados en ObreGestor (MySQL o su copia en este equipo)."""
        if not datos:
            return
        comp = datos.get('comportamiento') or {}
        docs = [dict(d) for d in datos.get('documentos') or []]
        sistema = (comp.get('sistema') or {}).get('contenido', '').strip()
        if sistema:                       # 3) wiki del sistema: se consulta como un documento general más
            docs.append({'id': 'sistema', 'ambito': 'general', 'id_especie': None, 'titulo': 'Cómo usar ObreVision',
                         'fuente': 'Equipo ObreVision', 'contenido': sistema, 'sistema': True})
        # Las instrucciones para Quibar que se escribieron como información no se leen al visitante:
        # las reglas con respuesta fija se cumplen tal cual y el resto va al prompt de sistema.
        from recuperacion import instrucciones as I
        sep = I.separar(docs)
        docs, self.reglas = sep.documentos, sep.reglas
        if sep.reglas or sep.indicaciones:
            log.info('Instrucciones de ObreGestor separadas del conocimiento: %d reglas, %d indicaciones.',
                     len(sep.reglas), len(sep.indicaciones))
        antes = PR.sistema()
        PR.aplicar_indicaciones(sep.indicaciones)
        PR.aplicar_comportamiento((comp.get('personalidad') or {}).get('contenido', ''),
                                  (comp.get('comunicacion') or {}).get('contenido', ''),
                                  (comp.get('accesible') or {}).get('contenido', ''))
        if recargar and PR.sistema() != antes:
            llm.recalentar_en_fondo()     # deja precargado el prompt nuevo para la próxima pregunta
        self.documentos_bd = docs
        if recargar:
            self.recargar()

    def recargar(self):
        e = self.fichas.especies
        self.resolutor = Resolutor({i: x['nombre_comun'] for i, x in e.items()},
                                   {i: x.get('nombre_cientifico') or '' for i, x in e.items()})
        self.conocimiento = Conocimiento(self.fichas, self.documentos_bd)

    # ================================================================== utilidades
    def _art(self, id_, mayus=False):
        return P.con_articulo(self.fichas.nombre(id_), self.resolutor.articulo(id_), mayus)

    def _de(self, id_):
        return P.de_articulo(self.fichas.nombre(id_), self.resolutor.articulo(id_))

    def _origen_ficha(self, id_):
        return f'Ficha #{id_:03d} del catálogo'

    def _resp(self, texto, tipo, ruta, especies=(), campo='', **kw):
        esp = list(especies)
        img = self.fichas.imagen(esp[0]) if len(esp) == 1 else ''
        return Respuesta(texto=texto, tipo=tipo, ruta=ruta, especies=esp, campo=campo, imagen=img, **kw)

    def _dialogo(self, texto, ruta='dialogo', **kw):
        return self._resp(texto, 'dialogo', ruta, **kw)

    def _conoce(self, id_) -> bool:
        return self.fichas.tiene_ficha(id_) or any(
            p.id_especie == id_ and p.origen.startswith('documento:') for p in self.conocimiento.pasajes)

    def _conocidas(self) -> list[int]:
        return [i for i in sorted(self.fichas.especies) if self._conoce(i)]

    def _gancho(self, id_) -> str:
        """Una oración llamativa del ave: dato curioso de la ficha o, si no hay, de sus documentos."""
        e = self.fichas.especies.get(id_) or {}
        texto = (e.get('dato_curioso') or '').strip() if len((e.get('dato_curioso') or '').strip()) >= 15 else ''
        if not texto:
            docs = [p for p in self.conocimiento.pasajes if p.id_especie == id_ and p.origen.startswith('documento:')]
            curiosos = [p for p in docs if 'curios' in p.seccion.lower()] or docs[1:] or docs
            texto = curiosos[0].texto if curiosos else (e.get('descripcion') or '')
        return ' '.join(_ORACIONES.split(texto.strip())[:1]).strip()

    @staticmethod
    def _lista_nombres(nombres: list[str], conjuncion: str = 'y') -> str:
        return ', '.join(nombres[:-1]) + f' {conjuncion} ' + nombres[-1] if len(nombres) > 1 else (nombres[0] if nombres else '')

    def _oracion_valida(self, p, oracion: str, id_: int) -> bool:
        """¿Esta oración habla solo del ave preguntada? En un trozo general que nombra a varias aves
        ("El cisne, la huala y otros zambullidores llevan crías en el lomo") una oración sin nombre o con
        otra ave puede ser de la otra: con Qwen terminaba en "el cisne es zambullidor y hace nidos flotantes"."""
        aves = set(self._aves_en(oracion))
        if p.id_especie == id_:
            return aves <= {id_}
        if set(p.menciona) - {id_}:
            return aves == {id_}
        return aves <= {id_}

    def _etiqueta_de(self, p, id_: int) -> str:
        """Etiqueta del trozo sin nombres de otras aves ("Pato rana frente a pato cuchara" -> solo el título)."""
        if p.seccion and set(self._aves_en(p.seccion)) - {id_}:
            return p.titulo
        return p.etiqueta

    def _fuentes_de(self, pasajes, id_: int) -> str:
        """Material para redactar sobre UNA ave: sus propios trozos completos y, de los trozos generales,
        solo las oraciones que son de esa ave."""
        lineas = []
        for p in pasajes:
            if p.id_especie == id_ and not (set(p.menciona) - {id_}):
                cuerpo = p.texto
            else:
                cuerpo = ' '.join(o for o in _ORACIONES.split(p.texto) if o.strip() and self._oracion_valida(p, o, id_))
            if cuerpo.strip():
                lineas.append(f'- {self._etiqueta_de(p, id_)}: {cuerpo}' if p.origen.startswith('documento:') else f'- {cuerpo}')
        return '\n'.join(lineas)

    def _fuentes_enfocadas(self, pasajes, pregunta: str, temas, id_: int, n: int) -> str:
        lineas = []
        for p in pasajes:
            oraciones = _ORACIONES.split(self.conocimiento.frases(self._texto(p), pregunta, temas, n=n + 2))
            frase = ' '.join([o for o in oraciones if self._oracion_valida(p, o, id_)][:n])   # solo lo de esta ave
            if frase:
                lineas.append(f'- {self._etiqueta_de(p, id_)}: {frase}' if p.origen.startswith('documento:') else f'- {frase}')
        return '\n'.join(lineas) or self._fuentes_de(pasajes, id_) or self._fuentes(pasajes)

    def _fuentes(self, pasajes) -> str:
        lineas = []
        for p in pasajes:
            if p.origen.startswith('documento:'):
                lineas.append(f'- {p.etiqueta}: {p.texto}')
            else:
                lineas.append(f'- {p.texto}')
        return '\n'.join(lineas)

    # ================================================================== entrada
    def responder(self, pregunta: str, mem: Memoria, cancelado=lambda: False, fase=None) -> Respuesta:
        """fase(estado): aviso opcional al orquestador cuando la respuesta pasa a redactarse con el modelo."""
        t0 = time.monotonic()
        self._aviso = fase or (lambda estado: None)
        it = detectar(pregunta)
        try:
            r = self._responder(pregunta, it, mem, cancelado)
        except Exception:  # noqa: BLE001
            log.exception('Error respondiendo %r', pregunta)          # el detalle va al registro, no al visitante
            r = self._dialogo(mem.frase(P.NO_ENTENDI_V), 'error', motivo='error_interno')
        r.ms = int((time.monotonic() - t0) * 1000)
        self._ficha(r, it, mem)
        if len(r.especies) == 1 and r.tipo in ('especie', 'sin_datos') and r.ruta not in ('cancelado', 'error'):
            mem.presentar(r.especies[0])                      # la conversación sigue sobre esta ave
        social = it.es_social or r.tipo == 'dialogo' or r.ruta == 'cancelado'
        if r.ruta == 'aclaracion':
            social = False
        mem.registrar(pregunta, f'{it.tipo}:{it.subtipo}' if it.subtipo else it.tipo, r, social=social)
        return r

    def _ficha(self, r: Respuesta, it: Intencion, mem: Memoria) -> None:
        """La tarjeta con foto aparece si el ave es nueva para el visitante, si la pidió o si es al azar.
        Nunca en saludos, agradecimientos ni respuestas que no son de un ave concreta."""
        if r.tipo not in ('especie',) or not r.especies or r.ruta in ('cancelado', 'error'):
            r.ficha, r.imagen = False, ''
            return
        if len(r.especies) > 1:                                   # comparación: se muestran las aves involucradas
            r.ficha = r.ficha or set(r.especies) != {mem.especie_visible}
            r.imagen = ''
            if r.ficha:
                mem.especie_visible = r.especies[-1]
            return
        id_ = r.especies[0]
        r.ficha = r.ficha or id_ != mem.especie_visible or bool(_PIDE_IMAGEN.search(it.texto))
        if r.ficha:
            mem.especie_visible = id_
        else:
            r.imagen = ''

    # ================================================================== recorrido
    def _responder(self, pregunta: str, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        # --- 1. Lo que no es una pregunta sobre aves: sin modelo y sin tocar el hilo de la conversación.
        if it.tipo == 'ruido':
            return self._dialogo(mem.frase(P.NO_ENTENDI_V), motivo='ruido')
        if it.tipo == 'manipulacion':
            return self._dialogo(mem.frase(P.TECNICO_V if it.subtipo == 'tecnico' else P.MANIPULACION_V), motivo='manipulacion')
        if self.reglas:                                   # "si el visitante dice X, responde Y" (ObreGestor)
            from recuperacion import instrucciones as I
            regla = I.aplicar(self.reglas, pregunta, it.tipo == 'correccion')
            if regla:
                if it.tipo == 'correccion':
                    mem.oferta = None
                return self._dialogo(regla.respuesta, 'indicacion', motivo='indicacion_obregestor')
        if _POR_QUE_SOLO.match(it.texto) and mem.ultima_intencion == 'sobre_quibar:favorita':
            return self._dialogo('Porque me parece ingenioso que construya su nido flotando sobre el agua. '
                                 'Pero es solo mi gusto: todas las aves del embalse son interesantes. ¿Te cuento más de la huala?',
                                 oferta=mem.oferta)
        if it.tipo == 'saludo':
            return self._dialogo(P.SALUDO if not mem.turnos else mem.frase(P.SALUDO_DE_NUEVO))
        if it.tipo == 'gracias':
            return self._dialogo(mem.frase(P.GRACIAS_V))
        if it.tipo == 'reaccion':
            return self._dialogo(mem.frase(P.REACCION_V))
        if it.tipo == 'despedida':
            return self._dialogo(mem.frase(P.DESPEDIDA_V), 'despedida')
        if it.tipo == 'ayuda':
            return self._dialogo(P.AYUDA)
        if it.tipo == 'sobre_quibar':
            return self._sobre_quibar(it, mem)
        if it.tipo == 'repetir':
            return mem.ultima if mem.ultima else self._dialogo(mem.frase(P.NO_ENTENDI_V))
        if it.tipo == 'correccion':
            mem.oferta = None
            return self._dialogo(mem.frase(P.CORRECCION_V), motivo='correccion')
        if it.tipo == 'negacion':
            mem.oferta, mem.pendiente, mem.campo_pendiente = None, [], ''
            return self._dialogo(mem.frase(P.NEGACION_V))
        if it.tipo == 'afirmacion':
            return self._afirmacion(it, mem, cancelado)
        if it.tipo == 'fuera_alcance' and not self.resolutor.resolver(pregunta).especies:
            # Precios, horarios y servicios no están en los documentos: no se busca un trozo "parecido".
            del_lugar = (self._lugar(pregunta, it, mem, cancelado, exigir_seccion=True)
                         if _LUGAR.search(it.texto) and it.subtipo != 'servicio' else None)
            return del_lugar or self._resp(mem.frase(P.FUERA_V), 'sin_datos', 'abstencion', motivo='fuera_alcance')

        # --- 2. Navegación entre aves.
        if it.tipo == 'anterior':
            id_ = mem.volver()
            if id_ is None:
                return self._dialogo(P.SIN_ANTERIOR, oferta={'tipo': 'otra'})
            return self._presentar(id_, mem, cancelado, intro=f'¡Claro! Volvamos con {self._art(id_)}. ')
        if _FOTO.search(it.texto) and it.tipo in ('pregunta', 'aleatoria'):
            ids = self.resolutor.resolver(pregunta).especies or ([mem.especie_actual] if mem.especie_actual else [])
            # "foto del cisne de cuello NEGRO": el color es parte del nombre, no una pregunta por su aspecto.
            if len(ids) == 1 and not T.de_consulta(self._sin_nombres(it.texto, ids)):
                i = ids[0]
                texto = (f'¡Aquí está {self._art(i)}! {self._gancho(i)}' if self.fichas.imagen(i)
                         else f'No tengo una foto {self._de(i)}, pero te cuento algo: {self._gancho(i)}')
                return self._resp(texto.strip(), 'especie', 'plantilla', [i], origen=self._origen_ficha(i),
                                  motivo='foto', ficha=True, oferta={'tipo': 'mas', 'especie': i})
        if it.tipo == 'aleatoria' and self.resolutor.resolver(pregunta).especies:
            it.tipo, it.temas = 'pregunta', ['curiosidades']   # "sorpréndeme con un dato de la huala": no es al azar
        if it.tipo in ('otra', 'aleatoria'):
            return self._otra(mem, cancelado, intro='¡Claro! Te muestro otra. ' if it.tipo == 'otra' and mem.aleatorias else '')

        # --- 3. ¿De qué ave(s) se habla?
        res = self.resolutor.resolver(pregunta)
        if res.especies or res.ambiguas:
            # "cisne de cuello NEGRO", "garza GRANDE": el nombre del ave no es el tema de la pregunta.
            it.temas = T.de_consulta(self._sin_nombres(it.texto, res.especies + res.ambiguas))
        tema_previo = mem.campo_pendiente
        if mem.pendiente and not res.especies:                 # respuesta a "¿te refieres al pato X o al Y?"
            elegida = self._elegir_de_pendiente(it.texto, mem.pendiente)
            if elegida:
                res.especies, res.ambiguas = [elegida], []
        mem.pendiente, mem.campo_pendiente = [], ''
        if tema_previo and res.especies and not it.temas and len(it.texto.split()) <= 5:
            it.temas = [tema_previo]                          # "¿qué come?" -> "¿de qué ave?" -> "la tagua"
            it.tipo = 'pregunta'

        if it.tipo == 'tiempo_real':
            esp = res.especies[:1]
            sobre = f' {self._de(esp[0])}' if esp else ''
            return self._resp(P.TIEMPO_REAL.format(sobre=sobre), 'sin_datos', 'abstencion', esp, motivo='tiempo_real')
        if it.tipo == 'fuera_catalogo' and not res.especies:
            nombre = _TILDES.get(it.fuera_catalogo, it.fuera_catalogo)
            return self._resp(f'El {nombre} no está entre las aves de mi catálogo de Angostura, así que no tengo información sobre él. '
                              f'Conozco {len(self._conocidas())} aves del embalse. ¿Quieres que te las nombre?',
                              'sin_datos', 'abstencion', motivo='fuera_catalogo', oferta={'tipo': 'lista'})
        sin_ave = not res.especies and not res.ambiguas
        # "¿en qué se diferencian los dos?", "¿cuál de los dos es más común?": las dos últimas aves de la conversación.
        if sin_ave and _LOS_DOS.search(it.texto) and mem.especie_anterior is not None and mem.especie_actual is not None \
                and mem.especie_anterior != mem.especie_actual:
            res.especies, sin_ave, it.tipo = [mem.especie_anterior, mem.especie_actual], False, 'pregunta'
        # "¿y el jergón?" después de "¿qué come el pato cuchara?": misma pregunta, otra ave.
        if res.especies and not it.temas and mem.tema_actual and re.match(r'^y (el|la|los|las) ', it.texto) \
                and len(it.texto.split()) <= 5:
            it.temas = [mem.tema_actual]
        if sin_ave and (it.tipo == 'lista' or (self._nombra_grupo(it.texto) and set(it.temas) <= {'comportamiento'})):
            return self._lista(it.texto)
        if sin_ave and it.tipo == 'guia':
            return self._guia(pregunta, it, mem, cancelado)
        if sin_ave and (it.tipo == 'inversa' or it.transversal):
            return self._transversal(pregunta, it, mem, cancelado)
        if sin_ave and _LUGAR.search(it.texto):
            lugar = self._lugar(pregunta, it, mem, cancelado, umbral=0.8)
            if lugar:
                return lugar

        especies = res.especies
        # Seguimiento: "¿y qué come?", "¿cómo son sus crías?", "¿es peligrosa?" se refieren al ave de la conversación.
        corta = len(it.texto.split()) <= 4
        if sin_ave and not especies and mem.especie_actual is not None and it.tipo == 'pregunta' \
                and (it.seguimiento or it.temas or corta):
            especies = [mem.especie_actual]
        # "¿qué patos hay?": se nombran todos, no se pregunta "¿cuál pato?".
        if res.ambiguas and res.generico and set(it.temas) <= {'presencia', 'observacion', 'habitat'} and re.search(rf'\b{res.generico}s\b', it.texto):
            nombres = [self._art(i) for i in res.ambiguas]
            return self._resp(f'En el embalse hay {len(nombres)}: {self._lista_nombres(nombres)}. ¿Sobre cuál quieres saber?',
                              'tema', 'plantilla', res.ambiguas, origen='Catálogo de especies', motivo='lista_generico',
                              oferta={'tipo': 'lista_corta', 'especies': res.ambiguas})
        if res.ambiguas:
            opciones = [{'id': i, 'nombre': self.fichas.nombre(i)} for i in res.ambiguas]
            mem.pendiente, mem.campo_pendiente = res.ambiguas, (it.temas[0] if it.temas else '')
            nombres = [P.a_articulo(self.fichas.nombre(i), self.resolutor.articulo(i)) for i in res.ambiguas]
            return self._resp(P.aclarar(nombres, res.generico), 'ambigua', 'aclaracion', opciones=opciones)
        if not especies:
            if it.temas:                                      # pidió un dato sin decir de qué ave: se pregunta
                mem.campo_pendiente = it.temas[0]
                return self._resp(P.SIN_ESPECIE, 'ambigua', 'aclaracion', temas=it.temas)
            general = self._lugar(pregunta, it, mem, cancelado)
            if general:
                return general
            return self._dialogo(mem.frase(P.NO_ENTENDI_V), 'aclaracion', motivo='sin_interpretacion')

        prefijo = '¡Ups, perdón! ' if it.correccion else ''
        if len(especies) > 1:
            return self._con_prefijo(prefijo, self._comparar(especies[:3], pregunta, it, mem, cancelado))
        id_ = especies[0]
        if not self._conoce(id_):
            return self._resp(P.ficha_vacia(self._de(id_)), 'sin_datos', 'abstencion', [id_])
        if not it.temas:                                       # "háblame del cisne": presentación
            return self._con_prefijo(prefijo, self._presentar(id_, mem, cancelado, pregunta=pregunta, detalle=it.detalle))
        return self._con_prefijo(prefijo, self._especie(id_, it.temas, pregunta, it, mem, cancelado))

    def _sin_nombres(self, texto: str, ids: list[int]) -> str:
        for i in ids:
            for nombre in (self.fichas.nombre(i), (self.fichas.especies.get(i) or {}).get('nombre_cientifico') or ''):
                for palabra in normalizar(nombre).split():
                    if len(palabra) > 2:
                        texto = re.sub(rf'\b{re.escape(palabra)}\b', ' ', texto)
        return ' '.join(texto.split())

    @staticmethod
    def _texto(p) -> str:
        """Texto del trozo sin la etiqueta "Cisne de cuello negro. Descripción:" de las fichas."""
        return p.texto.split(': ', 1)[-1] if p.origen.startswith('ficha:') else p.texto

    @staticmethod
    def _con_prefijo(prefijo: str, r: Respuesta) -> Respuesta:
        if prefijo and r.texto:
            r.texto = prefijo + r.texto
        return r

    # ================================================================== social
    def _sobre_quibar(self, it: Intencion, mem: Memoria) -> Respuesta:
        if it.subtipo == 'gusto':
            if mem.especie_actual is not None:
                return self._dialogo(f'¡Me encanta! {self._art(mem.especie_actual, mayus=True)} tiene lo suyo, como todas las aves del embalse.')
            return self._dialogo('¡Me encantan las aves del embalse! Cada una tiene su gracia.')
        if it.subtipo == 'preferencia':
            ids = self.resolutor.resolver(it.texto).especies[:2]
            if len(ids) == 2:
                return self._dialogo(f'¡Uf, no me hagas elegir! {self._art(ids[0], mayus=True)} y {self._art(ids[1])} me gustan por '
                                     'razones distintas. Si quieres, te cuento en qué se diferencian.',
                                     oferta={'tipo': 'comparar', 'especies': ids})
            return self._dialogo('¡Me gustan todas! Cada una tiene lo suyo. ¿Quieres que te muestre una al azar?', oferta={'tipo': 'otra'})
        if it.subtipo == 'favorita':
            # Preferencia del personaje, presentada como gusto y apoyada en un dato real de las fichas.
            huala = next((i for i in self._conocidas() if 'huala' in normalizar(self.fichas.nombre(i))), None)
            if huala and 'flotant' in normalizar(' '.join(p.texto for p in self.conocimiento.pasajes if p.id_especie == huala)):
                return self._dialogo('¡Uf, qué difícil! Si tengo que elegir, me quedo con la huala: me encanta que arme nidos '
                                     'que flotan sobre el agua. Pero eso es puro gusto de zorro, ¿eh? ¿Te cuento de ella?',
                                     oferta={'tipo': 'mas', 'especie': huala})
            return self._dialogo('¡Me gustan todas! Cada una tiene lo suyo. ¿Quieres que te muestre una al azar?',
                                 oferta={'tipo': 'otra'})
        return self._dialogo(mem.frase(P.SOBRE_QUIBAR.get(it.subtipo, P.SOBRE_QUIBAR['identidad'])))

    def _afirmacion(self, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        """"Sí" / "claro" / "dale": cumple lo que Quibar ofreció en el turno anterior."""
        oferta, mem.oferta = mem.oferta, None
        if not oferta:
            if mem.especie_actual is not None and _SI_EXPLICITO.match(it.texto):
                oferta = {'tipo': 'mas', 'especie': mem.especie_actual}
            else:
                return self._dialogo(mem.frase(P.REACCION_V))
        tipo = oferta.get('tipo')
        if tipo == 'otra':
            return self._otra(mem, cancelado)
        if tipo == 'lista':
            return self._lista('')
        if tipo == 'lista_corta' and oferta.get('especies'):
            ids = oferta['especies']
            mem.pendiente, mem.campo_pendiente = list(ids), ''      # la próxima respuesta elige una de estas
            return self._resp(f'¡Dale! ¿De cuál te cuento: {self._lista_nombres([self._art(i) for i in ids], "o")}?',
                              'ambigua', 'aclaracion', motivo='elegir_de_lista')
        if tipo == 'comparar' and len(oferta.get('especies') or []) == 2:
            a, b = oferta['especies']
            pregunta = f'¿En qué se diferencian {self._art(a)} y {self._art(b)}?'
            return self._comparar([a, b], pregunta, Intencion('pregunta', texto=normalizar(pregunta)), mem, cancelado)
        id_ = oferta.get('especie') if oferta.get('especie') is not None else mem.especie_actual
        if id_ is None:
            return self._otra(mem, cancelado)
        tema = oferta.get('tema') or self._tema_nuevo(id_, mem)
        if not tema:
            return self._presentar(id_, mem, cancelado)
        pregunta = f'Cuéntame sobre {T.HUMANO.get(tema, tema)} {self._de(id_)}'
        return self._especie(id_, [tema], pregunta, Intencion('pregunta', texto=normalizar(pregunta), temas=[tema]), mem, cancelado)

    def _tema_nuevo(self, id_, mem: Memoria) -> str:
        """Un tema del que haya información y que todavía no se haya conversado sobre esa ave."""
        disponibles = self.conocimiento.temas_de(id_)
        dichos = mem.temas_dichos(id_)
        for tema in ('curiosidades', 'alimentacion', 'reproduccion', 'habitat', 'comportamiento', 'migracion', 'conservacion', 'fisico'):
            if tema in disponibles and tema not in dichos:
                return tema
        return ''

    # ================================================================== generación
    def _generar(self, tarea: str, pregunta: str, fuentes: str, permitidas: list[int], mem: Memoria, cancelado, *,
                 temas=(), largo='normal', requeridas=(), fuentes_tema='', ave='', aves='', claves=None) -> tuple[str | None, str]:
        """Redacta con el modelo y valida. Un reintento con la corrección si la respuesta no sirve."""
        if not llm.disponible() or not fuentes.strip():
            return None, 'modelo_no_disponible' if fuentes.strip() else 'sin_fuentes'
        contexto = mem.resumen(self._art)
        anterior = mem.ultima.texto if mem.ultima is not None else ''
        try:
            getattr(self, '_aviso', lambda e: None)('generando')
        except Exception:  # noqa: BLE001
            log.exception('aviso de fase')
        correccion, motivo = '', ''
        tope = PR.MAX_TOKENS.get(largo, 140) + (60 if requeridas else 0)
        inicio = time.monotonic()
        for intento in range(2):
            salida = llm.chat(PR.mensajes(tarea, pregunta, fuentes, contexto, largo, correccion,
                                          accesible_=bool(getattr(mem, 'accesible', False))), tope,
                              temperatura=PR.TEMPERATURA if intento == 0 else 0.2, cancelado=cancelado)
            if salida is None:
                return None, 'cancelado'
            ok, motivo, texto = evaluar(salida, fuentes, permitidas, self.resolutor, self.fichas, pregunta=pregunta, claves=claves,
                                        temas=list(temas), fuentes_tema=fuentes_tema, requeridas=list(requeridas),
                                        anterior=anterior)
            if ok:
                return sin_relleno(texto, 'curiosidades' in temas, mem), 'ok'
            log.info('Respuesta del modelo rechazada (%s): %r', motivo, salida[:160])
            if motivo == 'sin_datos':                        # el modelo dice que no está en las fuentes: se respeta
                break
            if time.monotonic() - inicio > REINTENTO_MAX_S:  # el primer intento ya tardó: mejor el respaldo que esperar otro
                log.info('Sin reintento: el primer intento tardó %.1f s', time.monotonic() - inicio)
                break
            correccion = PR.CORRECCIONES.get(motivo, '').format(ave=ave, aves=aves, tema=', '.join(T.HUMANO.get(t, t) for t in temas))
        return None, motivo

    def _oferta_de(self, texto: str, id_: int | None) -> dict | None:
        """Qué ofreció Quibar al final de su respuesta, para entender un "sí" del visitante."""
        ultima = _ORACIONES.split(texto.strip())[-1] if texto.strip() else ''
        if '?' not in ultima:
            return None
        n = normalizar(ultima)
        if re.search(r'\b(otra|otro)\b', n):
            return {'tipo': 'otra'}
        if id_ is None:
            return None
        temas = T.de_consulta(n, 1)
        return {'tipo': 'tema', 'especie': id_, 'tema': temas[0]} if temas else {'tipo': 'mas', 'especie': id_}

    # ================================================================== rutas de contenido
    def _especie(self, id_, temas: list[str], pregunta: str, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        """Pregunta sobre un tema de un ave: solo trozos de ese tema; si no hay, se dice con honestidad."""
        e = self.fichas.especies.get(id_) or {}
        nombre = self._art(id_)
        usados, encontrados = [], []
        for tema in temas:
            encontrados = self.conocimiento.buscar(pregunta, [id_], k=4, temas=[tema], presupuesto=PRESUPUESTO,
                                                   afines=temas)
            if encontrados:
                usados = [tema]
                break
            if T.es_estrecho(tema):
                break                                        # "macho/hembra" sin datos: no se cambia de tema en silencio
        if not encontrados:
            return self._sin_dato(id_, temas, pregunta, mem)
        tema = usados[0]
        mem.anotar_tema(id_, tema)
        pasajes = [p for _, _, p in encontrados]
        sin_registro = self._si_no_sin_registro(id_, it.texto)
        if sin_registro:
            # "¿El pato cuchara bucea?": nada de lo preguntado aparece en su material. Qwen contestaba "sí" igual.
            frase = self._propias(self.conocimiento.frases(self._texto(pasajes[0]), pregunta, [tema], n=3), id_, 1)
            if set(self._aves_en(frase)) - {id_}:            # el trozo habla de otras aves: mejor un dato propio
                frase = self._gancho(id_)
            return self._resp(f'Eso no lo tengo registrado {self._de(id_)}. Lo que sí sé: {frase}', 'sin_datos', 'extracto',
                              [id_], origen=self._origen(pasajes[0]), temas=[tema], motivo='si_no_sin_registro')
        if re.search(r'\bcuant[oa]s\b', it.texto) and tema != 'presencia' and not any(re.search(r'\d', p.texto) for p in pasajes):
            frase = self._propias(self.conocimiento.frases(self._texto(pasajes[0]), pregunta, [tema], n=3), id_, 1)
            return self._resp(f'No tengo esa cifra registrada {self._de(id_)}. Lo que sí sé: {frase}', 'sin_datos', 'extracto',
                              [id_], origen=self._origen(pasajes[0]), temas=[tema], motivo='sin_cifra')
        campo = T.TEMA_CAMPO.get(tema, '')
        # Material enfocado: de cada trozo, solo las oraciones que tocan la pregunta y que son de esta ave.
        # Menos texto = menos de dónde inventar y menos espera en CPU (con Qwen real se colaban datos de otras aves).
        fuentes = self._fuentes_enfocadas(pasajes, pregunta, [tema], id_, 4 if it.detalle == 'detallada' else 3)
        if campo and e.get(campo) and f'ficha:{campo}' not in {p.origen for p in pasajes}:
            fuentes = f'- {P.NOMBRE_CAMPO.get(campo, campo)}: {e[campo]}\n' + fuentes
        texto, motivo = self._generar(PR.TAREAS['especie'].format(ave=nombre, sobre=f', sobre {T.HUMANO.get(tema, tema)}'),
                                      pregunta, fuentes, [id_], mem, cancelado, temas=[tema], largo=it.detalle,
                                      fuentes_tema=pasajes[0].texto, ave=nombre, claves=_claves_campo(campo, e))
        if motivo == 'cancelado':
            return self._resp('', 'especie', 'cancelado', [id_])
        if texto:
            return self._resp(texto, 'especie', 'generado', [id_], campo, origen=self._origen(pasajes[0]),
                              oferta=self._oferta_de(texto, id_), temas=[tema], motivo='ok')
        # Respaldo sin modelo (o si no pasó la validación): el dato exacto de la ficha o la frase precisa del documento.
        exacta = P.respuesta_campo(e, campo, self.resolutor.articulo(id_), self.fichas.categoria(id_)) if campo and e.get(campo) else None
        solo_nombre = tema == 'taxonomia' and not re.search(r'cientific|latin', normalizar(pregunta))  # "¿es un pato?"
        if exacta and tema != 'fisico' and not solo_nombre:
            siguiente = self._tema_nuevo(id_, mem)
            return self._resp(exacta, 'especie', 'plantilla', [id_], campo, origen=self._origen_ficha(id_), temas=[tema],
                              motivo=motivo, oferta={'tipo': 'tema', 'especie': id_, 'tema': siguiente} if siguiente else None)
        frase = self.conocimiento.frases(self._texto(pasajes[0]), pregunta, [tema], n=3 if it.detalle != 'detallada' else 4)
        frase = self._propias(frase, id_, 2 if it.detalle != 'detallada' else 3).strip()
        if frase:                                  # notas cargadas en ObreGestor sin mayúscula ni punto final
            frase = frase[0].upper() + frase[1:]
            if frase[-1] not in '.!?…':
                frase += '.'
        return self._resp(f'Sobre {nombre}: {frase}', 'especie', 'extracto', [id_], campo, origen=self._origen(pasajes[0]),
                          temas=[tema], motivo=motivo)

    def _sin_dato(self, id_, temas: list[str], pregunta: str, mem: Memoria) -> Respuesta:
        """No hay información del tema pedido: se reconoce y se ofrece lo que sí se sabe."""
        tema = temas[0]
        texto = f'No tengo registrado nada sobre {T.HUMANO.get(tema, tema)} {self._de(id_)}.'
        # Si la pregunta también tocaba otro tema con datos (ej. "apariencia"), se aporta eso.
        for otro in temas[1:]:
            extra = self.conocimiento.buscar(pregunta, [id_], k=1, temas=[otro])
            if extra:
                frase = self.conocimiento.frases(self._texto(extra[0][2]), pregunta, [otro], n=1)
                texto += f' Lo que sí sé de {T.HUMANO.get(otro, otro)}: {frase}'
                return self._resp(texto, 'especie', 'extracto', [id_], origen=self._origen(extra[0][2]),
                                  temas=temas, motivo='sin_dato_tema')
        siguiente = self._tema_nuevo(id_, mem)
        if siguiente:
            texto += f' Sí puedo contarte sobre {T.HUMANO.get(siguiente, siguiente)}. ¿Te interesa?'
        return self._resp(texto, 'sin_datos', 'abstencion', [id_], temas=temas, motivo='sin_dato_tema',
                          oferta={'tipo': 'tema', 'especie': id_, 'tema': siguiente} if siguiente else None)

    def _origen(self, p) -> str:
        if p.origen.startswith('documento:'):
            return p.titulo
        return self._origen_ficha(p.id_especie) if p.id_especie else p.titulo

    def _presentar(self, id_, mem: Memoria, cancelado, intro: str = '', pregunta: str = '', detalle: str = 'normal') -> Respuesta:
        """Presentación de un ave: qué es y un detalle llamativo."""
        mem.anotar_tema(id_, 'curiosidades')               # la presentación usa su aspecto y su dato curioso
        mem.anotar_tema(id_, 'fisico')
        nombre = self._art(id_)
        consulta = pregunta or f'cómo es {nombre} y un dato curioso'
        pasajes = [p for _, _, p in self.conocimiento.buscar(consulta, [id_], k=2, temas=['fisico'], presupuesto=900)]
        pasajes += [p for _, _, p in self.conocimiento.buscar(consulta, [id_], k=2, temas=['curiosidades'], presupuesto=700)]
        pasajes = list({p.origen + p.texto[:30]: p for p in pasajes}.values())
        fuentes = self._fuentes_de(pasajes, id_) or self._fuentes(pasajes)
        texto, motivo = self._generar(PR.TAREAS['presentar'].format(ave=nombre), pregunta or f'Preséntame {nombre}', fuentes, [id_],
                                      mem, cancelado, largo=detalle if detalle != 'breve' else 'normal', ave=nombre)
        if motivo == 'cancelado':
            return self._resp('', 'especie', 'cancelado', [id_])
        if texto:
            oferta = self._oferta_de(texto, id_) or {'tipo': 'mas', 'especie': id_}
            return self._resp(intro + texto, 'especie', 'generado', [id_], 'descripcion', origen=self._origen_ficha(id_),
                              oferta=oferta, ficha=True)
        gancho = self._gancho(id_)
        cuerpo = f'Te presento {nombre}. {gancho}' if gancho else f'Te presento {nombre}.'
        if intro:
            cuerpo = gancho or ''
        return self._resp(f'{intro}{cuerpo} ¿Quieres saber más de esta ave o te muestro otra?'.replace('  ', ' ').strip(),
                          'especie', 'plantilla', [id_], 'descripcion', origen=self._origen_ficha(id_),
                          oferta={'tipo': 'mas', 'especie': id_}, ficha=True, motivo=motivo)

    def _otra(self, mem: Memoria, cancelado, intro: str = '') -> Respuesta:
        """Un ave al azar que no se haya mostrado todavía en esta conversación (mientras queden)."""
        conocidas = self._conocidas()
        if not conocidas:
            return self._dialogo(P.SIN_ESPECIE)
        vistas = set(mem.aleatorias) | ({mem.especie_actual} if mem.especie_actual is not None else set())
        disponibles = [i for i in conocidas if i not in vistas]
        if not disponibles:                                   # ya se mostraron todas: se reinicia la ronda
            mem.aleatorias = []
            disponibles = [i for i in conocidas if i != mem.especie_actual] or conocidas
        id_ = self._azar.choice(disponibles)
        mem.aleatorias.append(id_)
        mem.presentar(id_)
        return self._con_prefijo(intro, self._presentar(id_, mem, cancelado))

    def _comparar(self, ids: list[int], pregunta: str, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        """Comparación: información de cada ave por separado (y la comparación directa si existe)."""
        if _COMUNES.search(it.texto) or 'presencia' in it.temas:
            # Con Qwen real: "el pato cuchara es más común por su tamaño" (falso: el jergón es común, el cuchara frecuente).
            orden = {'comun': 0, 'frecuente': 1, 'ocasional': 2, 'rara': 3}
            pres = {i: (self.fichas.especies.get(i) or {}).get('tipo_presencia') for i in ids}
            como = {'comun': 'muy seguido (es común)', 'frecuente': 'con frecuencia', 'ocasional': 'solo de vez en cuando',
                    'rara': 'muy rara vez'}
            partes = [f'{self._art(i, mayus=not k)} se ve {como.get(pres[i], "sin un dato de frecuencia")} en Angostura'
                      for k, i in enumerate(ids)]
            valores = [orden.get(pres[i], 9) for i in ids]
            if len(set(valores)) > 1 and min(valores) < 9:
                mas = ids[valores.index(min(valores))]
                cierre = f' Así que es más fácil ver {self._art(mas)}.'
            else:
                cierre = ' Según mis fichas, se ven más o menos igual de seguido.'
            return self._resp('; '.join(partes) + '.' + cierre, 'especie', 'plantilla', ids, 'tipo_presencia',
                              origen='Catálogo de especies', motivo='comparar_presencia', ficha=True)
        temas = [t for t in it.temas if t != 'similares'] or ['fisico']
        nombres = [self._art(i) for i in ids]
        directos = [p for _, _, p in self.conocimiento.buscar(pregunta, None, k=3, generales=True, temas=['similares'])
                    if set(ids) <= set(p.menciona)]
        bloques, por_ave = list(directos[:1]), {}
        for i in ids:
            encontrados = self.conocimiento.buscar(pregunta, [i], k=2, temas=temas, presupuesto=PRESUPUESTO // (len(ids) + 1))
            if not encontrados:
                encontrados = self.conocimiento.buscar(pregunta, [i], k=1, temas=['fisico'])
            por_ave[i] = [p for _, _, p in encontrados]
            bloques += por_ave[i]
        fuentes = self._fuentes(bloques)
        texto, motivo = self._generar(PR.TAREAS['comparar'].format(aves=self._lista_nombres(nombres)), pregunta, fuentes, ids,
                                      mem, cancelado, temas=temas, largo='normal' if it.detalle == 'breve' else it.detalle,
                                      requeridas=ids, aves=self._lista_nombres(nombres))
        if motivo == 'cancelado':
            return self._resp('', 'especie', 'cancelado', ids)
        for i in ids:
            mem.presentar(i)
        if texto:
            return self._resp(texto, 'especie', 'generado', ids, origen='Fichas del catálogo', temas=temas, ficha=True)
        if directos:
            frase = self.conocimiento.frases(self._texto(directos[0]), pregunta, temas, n=3)
            return self._resp(frase, 'especie', 'extracto', ids, origen=directos[0].titulo, temas=temas, ficha=True, motivo=motivo)
        partes = []
        for k, i in enumerate(ids):
            if por_ave.get(i):
                frase = self._propias(self.conocimiento.frases(self._texto(por_ave[i][0]), pregunta, temas, n=3), i, 1)
                partes.append(f'{"En cambio, " if k else ""}{self._art(i, mayus=not k)}: {frase}')
        texto = ' '.join(partes) or f'No tengo información suficiente para comparar a {self._lista_nombres(nombres)}.'
        return self._resp(texto, 'especie', 'extracto' if partes else 'abstencion', ids, origen='Fichas del catálogo',
                          temas=temas, ficha=bool(partes), motivo=motivo)

    def _transversal(self, pregunta: str, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        """Preguntas sobre varias aves: "¿qué aves migran más?", "¿cuáles tienen diferencias entre sexos?"."""
        temas = it.temas
        if it.superlativo and not temas:
            return self._resp('No tengo medidas para comparar a todas las aves entre sí, así que no puedo decirte cuál es la que más. '
                              'Sí puedo contarte cómo es cada una. ¿Por cuál te interesa?', 'sin_datos', 'abstencion', motivo='superlativo')
        # 1) Aves cuyos trozos mencionan TODAS las palabras concretas de la pregunta ("peces", "pico azul").
        por_contenido = self._aves_por_contenido(pregunta)
        # 2) Si no hay palabras concretas, un documento temático que responda justo esto ("los viajes más largos").
        generales = [] if por_contenido else [
            x for x in self.conocimiento.buscar(pregunta, None, k=3, generales=True, temas=temas or None, presupuesto=900)
            if x[1] >= 3.0 and self.conocimiento.calza_seccion(pregunta, x[2], temas)]
        # 3) El mejor trozo de cada ave (de las que calzan por contenido, o de todas).
        por_ave = []
        for i in (por_contenido or self._conocidas()):
            mejor = self.conocimiento.buscar(pregunta, [i], k=1, temas=temas or None)
            if not mejor and por_contenido:
                mejor = self.conocimiento.buscar(pregunta, [i], k=1)
            if mejor and (por_contenido or temas or mejor[0][1] >= 2.0):
                por_ave.append(mejor[0])
        por_ave.sort(key=lambda x: -x[0])
        por_ave = por_ave[:6]
        if not generales and not por_ave:
            return self._resp('No encontré aves que calcen con eso en mis fichas. ¿Puedes decirlo de otra forma o nombrar un ave?',
                              'sin_datos', 'abstencion', motivo='transversal_sin_coincidencia')
        if len(por_contenido) >= 2:
            # Varias aves calzan exacto ("¿qué ave come peces?"): la lista sale de las fichas, completa.
            # (Con Qwen real, el modelo nombraba solo una.)
            nombres = [self._art(i) for i in por_contenido]
            return self._resp(f'Según mis fichas, eso se menciona en {len(nombres)} aves: {self._lista_nombres(nombres)}. '
                              '¿Te cuento más de alguna?', 'tema', 'plantilla', por_contenido, origen='Fichas del catálogo',
                              temas=temas, motivo='lista_por_contenido', oferta={'tipo': 'lista_corta', 'especies': por_contenido})
        lineas = [f'- {p.etiqueta}: {p.texto}' for _, _, p in generales[:1]]
        for _, _, p in por_ave:
            lineas.append(f'- {self.fichas.nombre(p.id_especie)}: {self.conocimiento.frases(self._texto(p), pregunta, temas, n=2)}')
        fuentes = '\n'.join(lineas)
        # Solo puede nombrar las aves que trae el material (una sola si calzó exacto): así se detecta el cambio de ave.
        nombradas = self._nombradas(generales[0][2].texto) if generales else []
        permitidas = por_contenido or sorted(set(nombradas) | {p.id_especie for _, _, p in por_ave if p.id_especie})
        texto, motivo = self._generar(PR.TAREAS['transversal'], pregunta, fuentes, permitidas or self._conocidas(), mem,
                                      cancelado, temas=temas, largo='normal' if it.detalle == 'breve' else it.detalle,
                                      requeridas=nombradas[:4])
        if motivo == 'cancelado':
            return self._resp('', 'tema', 'cancelado')
        if texto and len(por_contenido) == 1:
            return self._resp(texto, 'especie', 'generado', por_contenido, origen=self._origen_ficha(por_contenido[0]),
                              temas=temas, ficha=True)
        if texto:
            return self._resp(texto, 'tema', 'generado', origen=generales[0][2].titulo if generales else 'Fichas del catálogo',
                              temas=temas, motivo='ok')
        if len(por_contenido) == 1:                            # respaldo: una sola ave calza exacto
            i = por_contenido[0]
            p = por_ave[0][2] if por_ave else None
            frase = self.conocimiento.frases(self._texto(p), pregunta, temas, n=3) if p else ''
            # Fuera las oraciones que hablan de otra ave (un trozo puede comparar: "la gaviota cambia su capucha…").
            frase = self._propias(frase, i, 2)
            return self._resp(f'Es {self._art(i)}. {frase}'.strip(), 'especie', 'extracto', [i],
                              origen=self._origen(p) if p else self._origen_ficha(i), temas=temas, motivo=motivo, ficha=True)
        if generales:                                          # respaldo: el documento temático
            p = generales[0][2]
            return self._resp(self.conocimiento.frases(self._texto(p), pregunta, temas, n=3), 'tema', 'extracto', origen=p.titulo,
                              temas=temas, motivo=motivo)
        if por_contenido and len(por_contenido) >= 2:          # respaldo: lista exacta por contenido
            nombres = [self._art(i) for i in por_contenido]
            return self._resp(f'Según mis fichas, eso se menciona en {len(nombres)} aves: {self._lista_nombres(nombres)}. '
                              '¿Te cuento más de alguna?', 'tema', 'plantilla', por_contenido, origen='Fichas del catálogo',
                              temas=temas, motivo=motivo)
        # respaldo: lo que dice cada ficha, citado (no una lista inferida que podría equivocarse)
        citas = [f'{self._art(p.id_especie, mayus=True)}: {self.conocimiento.frases(self._texto(p), pregunta, temas, n=1)}'
                 for _, _, p in por_ave[:3]]
        return self._resp('Esto dicen mis fichas. ' + ' '.join(citas), 'tema', 'extracto',
                          [p.id_especie for _, _, p in por_ave[:3]], origen='Fichas del catálogo', temas=temas, motivo=motivo)

    def _si_no_sin_registro(self, id_: int, texto_n: str) -> bool:
        """Pregunta de sí o no ("¿el pato cuchara bucea?") cuyo predicado no aparece en nada de lo que sé de esa ave."""
        if _INTERROGATIVA.search(texto_n) or ' o ' in f' {texto_n} ':
            return False
        nombre = set(terminos(self.fichas.nombre(id_))) | set(terminos(' '.join(self.resolutor.alias_de(id_))))
        palabras = [w for w in texto_n.split() if terminos(w) and terminos(w)[0] not in nombre
                    and terminos(w)[0] not in _GENERICOS_SI_NO and len(w) >= 4]
        predicado = [terminos(w)[0] for w in palabras]
        if not predicado:
            return False
        propio = ' '.join(self._propias(p.texto, id_, 99) for p in self.conocimiento.pasajes if p.id_especie == id_)
        material = set(terminos(propio))
        # Se aceptan también los sinónimos del dominio ("peligro" -> conservación, amenazas).
        ampliado = set(terminos(expandir(' '.join(palabras)))) | set(predicado)
        return not any(any(m[:4] == w[:4] for m in material if len(m) >= 4) for w in ampliado if len(w) >= 4)

    def _propias(self, frase: str, id_: int, n: int) -> str:
        """Oraciones que no hablan de otra ave (un trozo puede comparar: "el pato rana… El pato cuchara…")."""
        propias = [o for o in _ORACIONES.split(frase) if set(self._aves_en(o)) <= {id_}]
        return ' '.join(propias[:n]) or frase

    def _aves_en(self, texto: str) -> list[int]:
        """Aves nombradas, también por nombre corto ("el cisne", "la tagua")."""
        r = self.resolutor.resolver(texto)
        exactas = [] if r.aproximada else r.especies      # "agua" no es "tagua": solo coincidencias exactas
        return list(dict.fromkeys(self._nombradas(texto) + exactas))

    def _nombradas(self, texto: str) -> list[int]:
        """Aves del catálogo que un texto nombra, en orden de aparición."""
        n = normalizar(texto)
        pos = []
        for i in self._conocidas():
            nombre = normalizar(self.fichas.nombre(i))
            k = n.find(nombre)
            if k >= 0:
                pos.append((k, i))
        return [i for _, i in sorted(pos)]

    def _aves_por_contenido(self, pregunta: str) -> list[int]:
        from recuperacion.bm25 import terminos
        genericas = set(terminos('ave aves especie especies pajaro pajaros que cual cuales quien come comen comer coma vive viven '
                                 'vivir es son tiene tienen tenga hay puede pueden esta estan anda andan hace hacen tipo otra otro '
                                 'algun alguna mas chile embalse angostura lejos cerca desde donde muy poco mucho llegan llega'))
        contenido = [w for w in terminos(pregunta) if w not in genericas]
        # Si todo lo que queda son palabras de TEMA ("migratorias", "nocturnas"), no se busca por coincidencia literal:
        # con Qwen real, "migratorias" calzaba con fichas que dicen "no es migratoria".
        if not contenido or all(T.de_consulta(w) for w in contenido):
            return []
        encontradas = []
        for p in self.conocimiento.pasajes:
            if p.id_especie and p.id_especie not in encontradas and set(contenido) <= set(terminos(p.texto)):
                encontradas.append(p.id_especie)
        return sorted(encontradas)

    # ---------------------------------------------------------------- guía y lugar
    _CARACTER = re.compile(r'conflictiv|agresiv|territorial|peligros|brav|pele')
    _GUSTO = re.compile(r'bonit|lind|hermos|bell|tiern|simpatic|favorit|mejor|te gusta')
    _MEDIDA = re.compile(r'mas (grande|peque[nñ]|chic|alt|baj|larg|cort|pesad|livian|rapid|lent|veloz)|(el|la) (mayor|menor)')

    def _contexto_zona(self, limite: int = 17) -> tuple[str, list[int]]:
        lineas, ids = [], []
        for id_, e in self.fichas.especies.items():
            if not self._conoce(id_):
                continue
            cat = self.fichas.categoria(id_)
            pres = P.PRESENCIA.get(e.get('tipo_presencia'), '')
            etiqueta = ', '.join(x for x in (cat, pres) if x)
            lineas.append(f"- {e['nombre_comun']}{' (' + etiqueta + ')' if etiqueta else ''}: {self._gancho(id_)[:150]}")
            ids.append(id_)
        return '\n'.join(lineas[:limite]), ids

    def _guia(self, pregunta: str, it: Intencion, mem: Memoria, cancelado) -> Respuesta:
        """Recomendación u opinión: primero un documento temático que responda justo eso; si no, un panorama."""
        # "¿la más grande?" / "¿la más bonita?": no hay medidas ni existe una respuesta objetiva. Se dice así,
        # sin el modelo (con Qwen real inventaba una comparación).
        if self._MEDIDA.search(it.texto) or (self._GUSTO.search(it.texto) and not self._CARACTER.search(it.texto)):
            return self._guia_plantilla(it)
        tema = [] if it.superlativo else [   # "¿la más grande?": no hay medidas; no se busca un trozo parecido
            x for x in self.conocimiento.buscar(pregunta, None, k=3, presupuesto=PRESUPUESTO, generales=True, temas=it.temas or None)
            if x[1] >= 3.0 and self.conocimiento.calza_seccion(pregunta, x[2], it.temas)]
        if tema:
            fuentes = self._fuentes([p for _, _, p in tema])
            nombradas = self._nombradas(tema[0][2].texto)
            texto, motivo = self._generar(PR.TAREAS['transversal'], pregunta, fuentes, nombradas or self._conocidas(), mem,
                                          cancelado, temas=it.temas, largo='normal', requeridas=nombradas[:4])
            if motivo == 'cancelado':
                return self._resp('', 'tema', 'cancelado')
            if texto:
                return self._resp(texto, 'tema', 'generado', origen=tema[0][2].titulo, temas=it.temas)
            mejor = tema[0][2]
            return self._resp(self.conocimiento.frases(self._texto(mejor), pregunta, it.temas, n=3), 'tema', 'extracto',
                              origen=mejor.titulo, motivo='documento_tematico', temas=it.temas)
        fuentes, ids = self._contexto_zona()
        texto, motivo = self._generar(PR.TAREAS['guia'], pregunta, fuentes, ids, mem, cancelado, largo='normal')
        if motivo == 'cancelado':
            return self._resp('', 'tema', 'cancelado')
        if texto:
            return self._resp(texto, 'tema', 'generado', origen='Aves del embalse de Angostura', oferta=self._oferta_de(texto, None))
        return self._guia_plantilla(it)

    def _guia_plantilla(self, it: Intencion) -> Respuesta:
        con_dato = [(i, e) for i, e in self.fichas.especies.items()
                    if self.fichas.tiene_ficha(i) and (e.get('dato_curioso') or e.get('descripcion'))]
        con_dato.sort(key=lambda x: len(x[1].get('dato_curioso') or ''), reverse=True)
        total = len(self._conocidas())
        candidatos = con_dato[:6] or con_dato
        self._giro = getattr(self, '_giro', -1) + 1
        destacados = []
        for k in range(min(2, len(candidatos))):
            i, e = candidatos[(self._giro * 2 + k) % len(candidatos)]
            gancho = ' '.join(_ORACIONES.split((e.get('dato_curioso') or e.get('descripcion') or '').strip())[:1]).strip().rstrip('.… ')
            if len(gancho) > 140:
                corte = max(gancho.rfind(', ', 0, 140), gancho.rfind('; ', 0, 140))
                gancho = gancho[:corte] if corte > 60 else gancho[:140].rsplit(' ', 1)[0]
            destacados.append(f'{self._art(i)} — {gancho}' if gancho else self._art(i))
        if self._CARACTER.search(it.texto):
            apertura = 'Sobre cuál es la más brava no tengo registro, eso se ve mejor en terreno. '
        elif self._MEDIDA.search(it.texto):
            apertura = 'No tengo las medidas para compararlas por tamaño, pero te oriento igual. '
        elif self._GUSTO.search(it.texto):
            apertura = 'Eso va un poco en gustos. '
        else:
            apertura = ''
        if destacados:
            medio = f'De las {total} aves del embalse, te dejo un par que llaman la atención: {destacados[0]}'
            medio += f'; y {destacados[1]}' if len(destacados) > 1 else ''
            texto = f'{apertura}{medio}. ¿Te muestro alguna?'
        else:
            texto = f'{apertura}Conozco {total} aves del embalse. ¿Quieres que te las nombre?'
        return self._resp(texto, 'tema', 'plantilla', origen='Aves del embalse de Angostura', motivo='guia', oferta={'tipo': 'otra'})

    def _lugar(self, pregunta: str, it: Intencion, mem: Memoria, cancelado, umbral: float = 2.5,
               exigir_seccion: bool = False) -> Respuesta | None:
        """Preguntas sobre el observatorio, el embalse o temas generales: solo documentos generales."""
        encontrados = [x for x in self.conocimiento.buscar(pregunta, None, k=3, presupuesto=PRESUPUESTO, generales=True)
                       if x[1] >= umbral]
        if exigir_seccion and encontrados and not self.conocimiento.calza_seccion(pregunta, encontrados[0][2]):
            return None
        if not encontrados:
            return None
        fuentes = self._fuentes([p for _, _, p in encontrados])
        texto, motivo = self._generar(PR.TAREAS['lugar'], pregunta, fuentes, [], mem, cancelado, largo=it.detalle)
        if motivo == 'cancelado':
            return self._resp('', 'tema', 'cancelado')
        if texto:
            return self._resp(texto, 'tema', 'generado', origen=encontrados[0][2].titulo)
        p = encontrados[0][2]
        return self._resp(self.conocimiento.frases(self._texto(p), pregunta, it.temas, n=2), 'tema', 'extracto', origen=p.titulo, motivo=motivo)

    # ---------------------------------------------------------------- listas y aclaraciones
    def _nombra_grupo(self, t: str) -> bool:
        if re.search(r'\b(nocturn|diurn)', t) or _COMUNES.search(t):
            return True
        for c in self.fichas.categorias.values():
            clave = [w for w in c['nombre_categoria'].lower().replace('aves ', '').split() if len(w) > 4]
            if any(normalizar(k)[:6] in t for k in clave):
                return True
        return False

    def _lista(self, t: str) -> Respuesta:
        esp = self.fichas.especies
        filtro, titulo = None, 'En mi catálogo hay'
        if 'nocturn' in t:
            filtro, titulo = (lambda e: e.get('actividad') in ('nocturna', 'crepuscular')), 'Las aves nocturnas o crepusculares son'
        elif 'diurn' in t:
            filtro, titulo = (lambda e: e.get('actividad') == 'diurna'), 'Las aves diurnas son'
        elif _COMUNES.search(t):
            filtro, titulo = (lambda e: e.get('tipo_presencia') == 'comun'), 'Las más fáciles de ver en Angostura son'
        else:
            for cid, c in self.fichas.categorias.items():
                nombre = c['nombre_categoria'].lower()
                clave = [normalizar(w) for w in nombre.replace('aves ', '').split() if len(w) > 4]
                if clave and any(k[:6] in t for k in clave):
                    filtro, titulo = (lambda e, cid=cid: int(e.get('id_categoria') or 0) == cid), f'Las {nombre} son'
                    break
        nombres = [P.con_articulo(e['nombre_comun'], self.resolutor.articulo(e['id_especie']))
                   for e in esp.values() if (filtro(e) if filtro else True) and self._conoce(e['id_especie'])]
        if not nombres:
            return self._resp('No tengo aves de ese grupo en mi catálogo. ¿Quieres que te diga todas las que conozco?',
                              'sin_datos', 'abstencion', oferta={'tipo': 'lista'})
        cuenta = f'Conozco {len(nombres)} aves de Angostura: ' if not filtro else f'{titulo}: '
        return self._resp(cuenta + self._lista_nombres(nombres) + '. ¿Sobre cuál quieres saber?', 'tema', 'plantilla',
                          origen='Catálogo de especies')

    def _elegir_de_pendiente(self, texto: str, pendiente: list[int]) -> int | None:
        ordinales = {'primer': 0, 'primero': 0, 'uno': 0, 'segund': 1, 'segundo': 1, 'dos': 1, 'tercer': 2,
                     'tercero': 2, 'tres': 2, 'cuarto': 3, 'cuatro': 3, 'ultimo': len(pendiente) - 1}
        for palabra in texto.split():
            if palabra in ordinales and ordinales[palabra] < len(pendiente):
                return pendiente[ordinales[palabra]]
        from nlu.normalizar import tokens
        pal = set(tokens(texto))
        candidatos = []
        for i in pendiente:
            propias = set(tokens(self.fichas.nombre(i))) - {'pato', 'garza', 'de', 'del', 'la', 'el'}
            if propias & pal:
                candidatos.append(i)
        return candidatos[0] if len(candidatos) == 1 else None
