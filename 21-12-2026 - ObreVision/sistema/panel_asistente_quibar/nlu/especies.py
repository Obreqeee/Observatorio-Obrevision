"""Reconocimiento de especies en una pregunta.

Reglas (la meta es CERO especies equivocadas):
  1. Coincidencia exacta de nombre o alias, la más larga primero ("pato rana" gana a "pato").
  1b. Si no, la misma coincidencia exacta pero por sonido ("sisne"=cisne, "kuchara"=cuchara, "anteojiyo"=anteojillo).
  2. Si no hay exacta, coincidencia aproximada (errores de dictado) solo si es alta y única.
  3. Palabras genéricas ("pato", "garza") nunca eligen una especie: piden aclaración.
  4. Si dos especies quedan casi empatadas, también se pide aclaración.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from config import DATOS
from .normalizar import tokens

UMBRAL_APROX = 0.86
MARGEN_EMPATE = 0.04
# Palabras que nunca se comparan de forma aproximada (evitan falsos positivos: "eco"→"yeco").
NO_APROX = {'que', 'come', 'como', 'donde', 'vive', 'cual', 'cuales', 'hay', 'el', 'la', 'los', 'las', 'del',
            'de', 'un', 'una', 'es', 'esta', 'este', 'ese', 'esa', 'ave', 'aves', 'pajaro', 'sobre', 'dime',
            'cuentame', 'hablame', 'mas', 'y', 'o', 'por', 'para', 'con', 'sin', 'su', 'sus', 'se', 'lo', 'le'}


def fonetica(palabra: str) -> str:
    """Clave por sonido en español de Chile: c/k/qu, s/z/c(e,i), b/v, y/ll, h muda, letras dobles."""
    import re
    w = palabra.lower()
    w = w.replace('ch', '\x00').replace('qu', 'k').replace('ll', 'y').replace('w', 'gu')
    w = re.sub(r'c(?=[ei])', 's', w)
    w = w.replace('c', 'k').replace('z', 's').replace('v', 'b').replace('h', '').replace('x', 'ks')
    w = re.sub(r'(.)\1+', r'\1', w)
    return w.replace('\x00', 'ch')


@dataclass
class Resolucion:
    especies: list[int] = field(default_factory=list)   # reconocidas sin duda
    ambiguas: list[int] = field(default_factory=list)   # candidatas cuando hay que preguntar
    generico: str = ''                                   # palabra genérica que causó la duda
    aproximada: bool = False                             # se usó coincidencia aproximada


class Resolutor:
    def __init__(self, nombres: dict[int, str], cientificos: dict[int, str] | None = None):
        datos = json.loads((DATOS / 'alias_especies.json').read_text(encoding='utf-8'))
        self.genero = {int(k): v.get('genero', 'm') for k, v in datos['especies'].items()}
        self.alias: list[tuple[tuple[str, ...], int]] = []
        for id_, nombre in nombres.items():
            formas = {nombre}
            formas.update(datos['especies'].get(str(id_), {}).get('alias', []))
            if cientificos and cientificos.get(id_):
                formas.add(cientificos[id_])
            for f in formas:
                t = tuple(tokens(f))
                if t:
                    self.alias.append((t, int(id_)))
        # Más largas primero: "pato rana" debe ganar a "pato".
        self.alias.sort(key=lambda a: -len(a[0]))
        # Por sonido: solo nombres con alguna palabra de 4+ letras (evita choques entre palabras cortas).
        self.alias_fon = [(tuple(fonetica(w) for w in a), i) for a, i in self.alias if max(len(w) for w in a) >= 4]
        self.genericos = {tuple(tokens(k)): [int(x) for x in v] for k, v in datos.get('genericos', {}).items()}
        self.ids = set(int(i) for i in nombres)

    def articulo(self, id_: int) -> str:
        return 'la' if self.genero.get(id_) == 'f' else 'el'

    def alias_de(self, id_: int) -> list[str]:
        """Todos los nombres con que se reconoce un ave (para no confundirlos con lo que se pregunta)."""
        return [' '.join(a) for a, i in self.alias if i == id_]

    def resolver(self, texto: str) -> Resolucion:
        tk = tokens(texto)
        usados = [False] * len(tk)
        encontradas: list[int] = []
        # 1) exactas, más largas primero, sin solapar
        for alias, id_ in self.alias:
            n = len(alias)
            for i in range(len(tk) - n + 1):
                if tuple(tk[i:i + n]) == alias and not any(usados[i:i + n]):
                    for j in range(i, i + n):
                        usados[j] = True
                    if id_ not in encontradas:
                        encontradas.append(id_)
        if encontradas:
            return Resolucion(especies=encontradas)
        # 1b) exactas por sonido (errores de tipeo/dictado que suenan igual)
        tf = [fonetica(w) for w in tk]
        for alias, id_ in self.alias_fon:
            n = len(alias)
            for i in range(len(tf) - n + 1):
                if tuple(tf[i:i + n]) == alias and not any(usados[i:i + n]):
                    if n == 1 and tk[i] in NO_APROX:
                        continue
                    for j in range(i, i + n):
                        usados[j] = True
                    if id_ not in encontradas:
                        encontradas.append(id_)
        if encontradas:
            return Resolucion(especies=encontradas, aproximada=True)
        # 2) genéricas
        for gen, ids in self.genericos.items():
            n = len(gen)
            for i in range(len(tk) - n + 1):
                if tuple(tk[i:i + n]) == gen:
                    ids_ok = [x for x in ids if x in self.ids]
                    if len(ids_ok) == 1:
                        return Resolucion(especies=ids_ok)
                    return Resolucion(ambiguas=ids_ok, generico=' '.join(gen))
        # 3) aproximadas
        mejores: dict[int, float] = {}
        for alias, id_ in self.alias:
            n = len(alias)
            objetivo = ' '.join(alias)
            if len(objetivo) < 5:
                continue
            for i in range(len(tk) - n + 1):
                ventana = tk[i:i + n]
                if all(w in NO_APROX for w in ventana):
                    continue
                cand = ' '.join(ventana)
                if abs(len(cand) - len(objetivo)) > 3:
                    continue
                r = SequenceMatcher(None, cand, objetivo).ratio()
                if r >= UMBRAL_APROX and r > mejores.get(id_, 0):
                    mejores[id_] = r
        if not mejores:
            return Resolucion()
        orden = sorted(mejores.items(), key=lambda x: -x[1])
        if len(orden) > 1 and orden[0][1] - orden[1][1] < MARGEN_EMPATE:
            return Resolucion(ambiguas=[i for i, r in orden if orden[0][1] - r < MARGEN_EMPATE], aproximada=True)
        return Resolucion(especies=[orden[0][0]], aproximada=True)
