"""Instrucciones escritas en la información de Quibar (ObreGestor > Quibar > información).

En ObreGestor se cargan .md/.txt de conocimiento, pero a veces también se escriben ahí indicaciones para
Quibar ("Si el visitante dice «te equivocaste», responder «Lo siento…»"). Esas líneas NO son información para
el visitante: si entraban al buscador, Quibar las leía tal cual. Aquí se separan:

  * Regla con frases entre comillas ("si dice «X» o «Y» … responde «Z»"): se cumple tal cual, sin modelo.
  * Indicación general ("No menciones precios", "Responde siempre en tono amable"): va a las indicaciones del
    prompt de sistema (generacion/prompts.py), DESPUÉS de lo editable y ANTES de las reglas fijas, así nunca
    puede pedir inventar datos ni saltarse el validador.
  * Lo demás del documento sigue siendo conocimiento normal.

Las indicaciones también se pueden marcar a propósito: título que empiece con «Instrucción», «Indicación»
o «Reglas para Quibar», una sección «## Instrucciones», o líneas que empiecen con «Instrucción:» / «Quibar:».
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from nlu.normalizar import normalizar

_COMILLAS = re.compile(r'["“”«»]([^"“”«»]{2,240})["“”«»]')
_TITULO_INSTRUCCION = re.compile(r'^(instruccion|instrucciones|indicacion|indicaciones|reglas? (de|para) (quibar|respuestas?|responder)'
                                 r'|como (debe )?responder|como debe responder quibar)\b')
_MARCA_LINEA = re.compile(r'^\s*(instruccion|indicacion|regla|quibar)\s*:', re.I)
_VERBO = (r'(responde|responder|respondele|contesta|contestar|contestale|di|decir|dile|decirle|dira|diras|debes|deberas|debe'
          r'|tienes que|tiene que|menciona|mencionar|evita|evitar|usa|usar|saluda|saludar|habla|hablar|pide|pedir|ofrece|ofrecer'
          r'|explica|explicar|recomienda|recomendar|invita|invitar|disculpate|pide disculpas)')
_CONDICION = re.compile(r'^(si|cuando|en caso de que|ante|frente a)\s+(el|la|los|las|un|una|algun|alguna|alguien|te|le|les|se|visitante|persona|usuario|nino|nina)\b'
                        r'.*\b' + _VERBO + r'\b')
_ORDEN = re.compile(r'^(responde|responder|contesta|contestar|dile|di que|debes|tienes que|quibar (debe|tiene que|no debe|nunca|siempre)'
                    r'|no (digas|respondas|contestes|menciones|hables|uses|inventes|saludes)|nunca (digas|respondas|menciones|hables|uses|inventes)'
                    r'|siempre (responde|contesta|di|menciona|habla|usa|saluda|termina|ofrece)|evita|recuerda (decir|mencionar|responder))\b')


@dataclass
class Regla:
    disparadores: list[str]            # lo que diría el visitante (normalizado)
    respuesta: str                     # lo que Quibar debe responder, tal cual
    origen: str = ''
    correccion: bool = False           # los disparadores son quejas tipo "te equivocaste"


@dataclass
class Separado:
    documentos: list[dict] = field(default_factory=list)      # conocimiento (sin las instrucciones)
    reglas: list[Regla] = field(default_factory=list)
    indicaciones: list[str] = field(default_factory=list)


def es_instruccion(linea: str) -> bool:
    if _MARCA_LINEA.match(linea):
        return True
    n = normalizar(linea).strip(' .-*')
    return bool(n) and bool(_CONDICION.match(n) or _ORDEN.match(n))


def _bloques(texto: str) -> list[str]:
    """Párrafos y viñetas, sin perder los títulos (##)."""
    salida, actual = [], []
    for linea in (texto or '').replace('\r\n', '\n').split('\n'):
        l = linea.strip()
        if not l or l.startswith('#') or re.match(r'^[-*•]\s+', l):
            if actual:
                salida.append(' '.join(actual))
                actual = []
            if l:
                salida.append(l)
            continue
        actual.append(l)
    if actual:
        salida.append(' '.join(actual))
    return salida


_RESPONDER = re.compile(r'\b(responde|responder|respondele|responda|contesta|contestar|contestale|conteste|di|decir|dile|decirle'
                        r'|diga|dira|diras|disculpate|pide disculpas)\b')


def regla_de(texto: str, origen: str = '') -> Regla | None:
    """'Si el visitante dice "A", "B" o similar, responder "C"' -> Regla(['a', 'b'], 'C').
    También en orden inverso: 'Responde "C" cuando digan "A"'."""
    limpio = _MARCA_LINEA.sub('', texto).strip()
    citas = list(_COMILLAS.finditer(limpio))
    if len(citas) < 2:
        return None
    previo, idx = 0, None
    for i, m in enumerate(citas):
        hueco = normalizar(limpio[previo:m.start()])
        if _RESPONDER.search(hueco) and (i > 0 or re.match(r'^\W*(responde|contesta|di|dile|disculpate)', normalizar(limpio[:m.start()]))):
            idx = i
            break
        previo = m.end()
    if idx is None:
        return None
    respuesta = citas[idx].group(1).strip()
    otras = citas[:idx] if idx > 0 else citas[1:]
    disparadores = [normalizar(m.group(1)).strip() for m in otras]
    disparadores = [d for d in disparadores if len(d) >= 2]
    if not disparadores or not respuesta:
        return None
    from nlu.intencion import detectar
    correccion = any(detectar(d).tipo == 'correccion' for d in disparadores)
    return Regla(disparadores, respuesta, origen, correccion)


def separar(documentos: list[dict]) -> Separado:
    res = Separado()
    for d in documentos or []:
        if d.get('sistema'):
            res.documentos.append(d)
            continue
        titulo = str(d.get('titulo') or '')
        todo = _TITULO_INSTRUCCION.match(normalizar(titulo).strip()) is not None
        quedan, en_seccion_instr, quitado = [], False, False
        for b in _bloques(str(d.get('contenido') or '')):
            if b.startswith('#'):
                en_seccion_instr = _TITULO_INSTRUCCION.match(normalizar(b.lstrip('# ')).strip()) is not None
                quedan.append(b)
                continue
            if todo or en_seccion_instr or es_instruccion(b):
                regla = regla_de(b, titulo)
                if regla:
                    res.reglas.append(regla)
                else:
                    res.indicaciones.append(_MARCA_LINEA.sub('', re.sub(r'^[-*•]\s+', '', b)).strip())
                quitado = True
                continue
            quedan.append(b)
        if not quitado:
            res.documentos.append(d)                       # sin instrucciones: el documento queda tal cual
        elif any(not q.startswith('#') for q in quedan):
            res.documentos.append(dict(d, contenido='\n\n'.join(quedan)))
    return res


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def aplicar(reglas: list[Regla], texto: str, es_correccion: bool) -> Regla | None:
    """La regla que corresponde a lo que dijo el visitante, si hay alguna."""
    n = normalizar(texto).strip(' .,!?¿¡')
    if not n:
        return None
    palabras = set(n.split())
    for r in reglas:
        for d in r.disparadores:
            if d and (d in n or (len(n.split()) >= 3 and n in d) or _jaccard(palabras, set(d.split())) >= 0.6):
                return r
    if es_correccion:                       # "o similar": cualquier queja si la regla era para quejas
        return next((r for r in reglas if r.correccion), None)
    return None
