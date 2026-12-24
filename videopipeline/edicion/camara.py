"""La cámara del montaje: qué plano hay en cada instante y cómo encuadra la fuente.

Un `Plano` es un tramo con un encuadre; un `Encuadre`, el recuadro del lienzo que ocupa
la imagen y qué punto de la fuente cae en su centro, a qué escala. Los planos que pide el
plan mandan; el resto se rellena solo, al ritmo del estilo y cortando entre frases, para
que la imagen nunca se quede quieta.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from videopipeline.edicion.fuente import Fuente
from videopipeline.edicion.lienzo import H, W, frenada, suave
from videopipeline.edicion.personas import Elenco
from videopipeline.vertical import ancho_ventana_cara, es_ya_vertical

MODOS = ("normal", "medio", "cerca", "frase", "foco", "panel")
JUNTA = 860  # y donde acaba el panel de arriba
CABEZA_FUERA = 150  # px que la cabeza asoma por encima de la junta
BARBILLA = 1300  # más abajo, los subtítulos taparían la boca
ALTO_MEDIO = 1240  # px de alto del plano medio, entre dos franjas de fondo
ALTO_FRASE, CARA_FRASE = 1120, 500  # la imagen y la cara con una frase gigante debajo
DESLIZA = 0.42  # s que tarda la cámara en ir de un encuadre a otro cuando no corta
EMPUJE = 0.05  # acercamiento lento a lo largo de cada plano
CARA_MAX = 780  # px de alto de la cara: más cerca agobia
ESCALA_MAX = 2.9  # más ampliación se ve borrosa


@dataclass(frozen=True)
class Plano:
    t0: float
    t1: float
    modo: str = "normal"
    cerca: float = 1.0  # acercamiento extra sobre el encuadre del modo
    persona: int | None = None
    caja: tuple[float, float, float, float] | None = None  # foco: x, y, w, h en la fuente
    desliza: bool = False  # llega moviéndose desde el plano anterior; si no, corta


@dataclass(frozen=True)
class Encuadre:
    x: float
    y: float
    w: float
    h: float
    cx: float
    cy: float
    escala: float

    def a_lienzo(self, px: float, py: float) -> tuple[float, float]:
        return (self.x + self.w / 2 + (px - self.cx) * self.escala,
                self.y + self.h / 2 + (py - self.cy) * self.escala)


def mezclar(a: Encuadre, b: Encuadre, k: float) -> Encuadre:
    campos = ("x", "y", "w", "h", "cx", "cy", "escala")
    return Encuadre(*(getattr(a, c) + (getattr(b, c) - getattr(a, c)) * k for c in campos))


def base(f: Fuente, t: float) -> Encuadre:
    """El encuadre con el que se cortó el short, sin movimiento."""
    if es_ya_vertical(f.ancho, f.alto):  # entero, con el fondo a los lados si es más estrecho
        w = min(W, round(H * f.ancho / f.alto))
        return Encuadre((W - w) / 2, 0, w, H, f.ancho / 2, f.alto / 2, H / f.alto)
    if f.encuadre == "central":
        return Encuadre(0, 0, W, H, f.ancho / 2, f.alto / 2, max(W / f.ancho, H / f.alto))
    ancho, cx = f.ancho, f.ancho / 2
    if f.encuadre == "cara":
        ancho = ancho_ventana_cara(f.ancho, f.alto)
        x = next((x for s, x in reversed(f.cara) if s <= t), f.cara[0][1] if f.cara else (f.ancho - ancho) // 2)
        cx = min(max(0, x), f.ancho - ancho) + ancho / 2
    h = round(W * f.alto / ancho) // 2 * 2
    return Encuadre(0, (H - h) // 2, W, h, cx, f.alto / 2, W / ancho)


def dentro(e: Encuadre, util: tuple[float, float, float, float]) -> Encuadre:
    """El mismo encuadre, corrido lo justo para no enseñar fuera de `util` (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = util
    esc = max(e.escala, e.w / (x1 - x0), e.h / (y1 - y0))
    mw, mh = e.w / 2 / esc, e.h / 2 / esc
    return replace(e, escala=esc, cx=min(max(e.cx, x0 + mw), x1 - mw), cy=min(max(e.cy, y0 + mh), y1 - mh))


def util(f: Fuente, elenco: Elenco | None, t: float, persona: int | None = None) -> tuple[float, float, float, float]:
    """La parte de la fuente con imagen, sin las franjas negras de la cámara; con `persona`,
    solo su ventana de la videollamada."""
    if elenco is None:
        return 0, 0, f.ancho, f.alto
    x0, y0, x1, y1 = elenco.util(t) if persona is None else elenco.ventana(persona, t)
    return x0 * f.ancho, y0 * f.alto, x1 * f.ancho, y1 * f.alto


def encuadre(p: Plano, f: Fuente, elenco: Elenco | None, t: float) -> Encuadre:
    """El encuadre de `p` en `t`, con su empuje lento."""
    b, u = base(f, t), util(f, elenco, t, p.persona if p.modo in ("medio", "cerca", "frase", "panel") else None)
    uw, uh = u[2] - u[0], u[3] - u[1]
    if b.h < H and f.encuadre != "cara":  # la franja entera, sin el negro de los lados
        alto = min(H, round(W * uh / uw) // 2 * 2)
        b = Encuadre(0, (H - alto) // 2, W, alto, (u[0] + u[2]) / 2, (u[1] + u[3]) / 2, W / uw)
    empuje = 1 + EMPUJE * suave((t - p.t0) / max(p.t1 - p.t0, 3.0))
    cara = elenco.cara(p.persona, t) if elenco and p.persona is not None else None
    if p.modo == "cerca" and cara:
        esc = max(W / uw, H / uh) * (1.0 if uw > uh else 1.28)
        esc = max(min(esc * p.cerca * empuje, ESCALA_MAX, CARA_MAX / (cara.h * f.alto)), W / uw, H / uh)
        # la cara por encima del centro y la barbilla sobre los subtítulos
        y = min(0.43 * H, BARBILLA - 0.62 * cara.h * f.alto * esc)
        return dentro(Encuadre(0, 0, W, H, cara.x * f.ancho, cara.y * f.alto + (H / 2 - y) / esc, esc), u)
    if p.modo == "frase" and cara and b.h < H:  # la persona arriba y la mitad de abajo para el texto
        alto_cara = cara.h * f.alto
        esc = max(min(CARA_FRASE / alto_cara, ESCALA_MAX), ALTO_FRASE / uh, W / uw) * empuje
        return dentro(Encuadre(0, 0, W, ALTO_FRASE, cara.x * f.ancho, cara.y * f.alto + 0.05 * alto_cara, esc), u)
    if p.modo == "medio" and cara and b.h < H:
        esc = max(ALTO_MEDIO / uh, W / uw) * p.cerca * empuje
        return dentro(Encuadre(0, (H - ALTO_MEDIO) // 2, W, ALTO_MEDIO, cara.x * f.ancho, b.cy, esc), u)
    if p.modo == "panel":
        if cara:
            alto_cara = cara.h * f.alto
            coronilla = max(u[1], cara.y * f.alto - 0.85 * alto_cara)
            arriba = JUNTA - CABEZA_FUERA
            # la cabeza entera entre el panel y los subtítulos, aunque la imagen no llene el ancho
            esc = min((BARBILLA - arriba) / 1.47 / alto_cara, ESCALA_MAX) * empuje
            if uw > uh:
                esc = max(esc, W / uw)
            else:  # una fuente vertical queda como una tarjeta, con márgenes
                esc = min(esc, W / uw)
            y = JUNTA - 200  # más alto que la junta: de ahí sale la cabeza que asoma
            y = max(y, arriba - (coronilla - u[1]) * esc)
            alto = min(H, arriba + (u[3] - coronilla) * esc) - y
            ancho = min(W, uw * esc)
            cy = coronilla + (y + alto / 2 - arriba) / esc
            return dentro(Encuadre((W - ancho) / 2, y, ancho, alto, cara.x * f.ancho, cy, esc), u)
        if b.h < H:  # la franja de vídeo, bajo el panel
            return replace(b, y=JUNTA + 40)
        esc = b.escala
        return dentro(Encuadre(0, JUNTA - 200, W, H - JUNTA + 200, f.ancho / 2, f.alto / 2, esc), u)
    if p.modo == "foco" and p.caja:
        x, y, w, h = p.caja
        esc = min(max(720 / max(1.0, w), 1.1 * b.escala), 2.8 * b.escala, ESCALA_MAX) * empuje
        marco = b if b.h >= H else Encuadre(0, 330, W, 900, 0, 0, 1)
        return dentro(replace(marco, cx=x + w / 2, cy=y + h / 2, escala=esc), u)
    esc = b.escala * p.cerca * empuje
    if cara and b.h >= H:  # a marco completo, el acercamiento va a la cara
        return dentro(replace(b, cx=b.cx + (cara.x * f.ancho - b.cx) * min(1.0, 4 * (p.cerca - 1)),
                               cy=b.cy + (cara.y * f.alto - b.cy) * min(1.0, 2 * (p.cerca - 1)), escala=esc), u)
    return dentro(replace(b, escala=esc), u)


class Camara:
    """El encuadre de cada instante a partir de los planos (seguidos y sin huecos)."""

    def __init__(self, f: Fuente, elenco: Elenco | None, planos: list[Plano]):
        self.f, self.elenco, self.planos = f, elenco, planos

    def plano(self, t: float) -> int:
        return next((i for i, p in enumerate(self.planos) if t < p.t1), len(self.planos) - 1)

    def en(self, t: float) -> Encuadre:
        i = self.plano(t)
        p = self.planos[i]
        e = encuadre(p, self.f, self.elenco, t)
        if i and p.desliza and t - p.t0 < DESLIZA:
            anterior = encuadre(self.planos[i - 1], self.f, self.elenco, p.t0)
            return mezclar(anterior, e, frenada((t - p.t0) / DESLIZA))
        return e

    def cara_lienzo(self, t: float) -> tuple[float, float, float] | None:
        """(x, y, alto) en el lienzo de la cara del plano, o None."""
        p = self.planos[self.plano(t)]
        if self.elenco is None or p.persona is None:
            return None
        c, e = self.elenco.cara(p.persona, t), self.en(t)
        return *e.a_lienzo(c.x * self.f.ancho, c.y * self.f.alto), c.h * self.f.alto * e.escala


def fuente_de(e: Encuadre, X: float, Y: float) -> tuple[float, float]:
    """El punto de la fuente que cae en (X, Y) del lienzo."""
    return e.cx + (X - e.x - e.w / 2) / e.escala, e.cy + (Y - e.y - e.h / 2) / e.escala


def _cortar_en(t0: float, t1: float, marcas: list[float], ritmo: tuple[float, float]) -> list[float]:
    """Instantes de corte dentro de (t0, t1): en una marca (inicio de frase o corte de la
    fuente) entre ritmo[0] y ritmo[1] s después del anterior o, si no hay, a los ritmo[1] s."""
    cortes = [t0]
    while t1 - cortes[-1] > ritmo[1]:
        a, b = cortes[-1] + ritmo[0], min(cortes[-1] + ritmo[1], t1 - ritmo[0])
        cortes.append(min((m for m in marcas if a <= m <= b), key=lambda m: abs(m - (a + b) / 2), default=max(a, b)))
    return cortes[1:]


def dirigir(pedidos: list[Plano], f: Fuente, elenco: Elenco | None, marcas: list[float],
            ritmo: tuple[float, float], desliza: bool, forzados: tuple[float, ...] = (),
            entero: Callable[[float, float], bool] = lambda t0, t1: False) -> list[Plano]:
    """Todos los planos del vídeo: los `pedidos` y, en los huecos, una alternancia de
    planos abiertos y cerrados que cambia entre frases. `desliza`: la cámara llega
    moviéndose en lugar de cortar (estilos sobrios). En los `forzados` (las transiciones)
    siempre se cambia de plano. `entero(t0, t1)`: hay algo en la imagen, además de la
    persona, que el plano medio cortaría."""
    if not f.limpia:
        return [Plano(0, f.dur)]
    planos: list[Plano] = []
    marcas = sorted(marcas)
    orden = 0

    def rellenar(t0: float, t1: float) -> None:
        nonlocal orden
        if t1 - t0 < 0.05:
            return
        # donde cambia quién sale en pantalla (de la persona a su monitor) siempre hay corte
        quiebros = [c for c in (elenco.cortes if elenco else ()) if t0 + 0.3 < c < t1 - 0.3
                    and bool(elenco.presentes(c - 0.3, c - 0.1)) != bool(elenco.presentes(c + 0.1, c + 0.3))]
        quiebros += [c for c in forzados if t0 + 0.3 < c < t1 - 0.3]
        limites = [t0, *sorted(quiebros), t1]
        for a, b in zip(limites, limites[1:]):
            puntos = [a, *_cortar_en(a, b, marcas, ritmo), b]
            for c, d in zip(puntos, puntos[1:]):
                persona = elenco.quien(c, d) if elenco else None
                previo = planos[-1] if planos else None
                abierto = previo is None or previo.modo in ("cerca", "frase", "foco", "panel")
                if persona is not None and not abierto:
                    planos.append(Plano(c, d, "cerca", (1.0, 1.14)[orden // 2 % 2], persona, desliza=desliza))
                elif persona is not None:
                    planos.append(Plano(c, d, "medio", 1.0, persona, desliza=desliza))
                else:  # sin nadie en grande: se alterna el acercamiento a la propia pantalla
                    cerca = 1.0 if previo is None or previo.persona is not None or previo.cerca > 1 else 1.16
                    planos.append(Plano(c, d, "normal", cerca, desliza=True))
                orden += 1

    t = 0.0
    for p in sorted(pedidos, key=lambda p: p.t0):
        p = replace(p, t0=max(p.t0, t), t1=min(p.t1, f.dur))
        if p.t1 - p.t0 < 0.3:
            continue
        rellenar(t, p.t0)
        if p.persona is None and p.modo != "foco" and elenco:
            p = replace(p, persona=elenco.quien(p.t0, p.t1))
        if p.modo == "cerca" and p.persona is None:  # no hay cara a la que acercarse
            p = replace(p, modo="normal", cerca=1.3)
        planos.append(p)
        t = p.t1
    rellenar(t, f.dur)
    # tras un panel o un acercamiento a la pantalla la cámara vuelve moviéndose
    planos = [replace(p, desliza=p.desliza or a.modo in ("panel", "foco")) for a, p in zip([Plano(0, 0), *planos], planos)]
    planos = [replace(p, modo="normal") if p.modo == "medio" and (p.persona is None or entero(p.t0, p.t1)
              or len(elenco.presentes(p.t0, p.t1)) != 1) else p for p in planos]
    return planos or [Plano(0, f.dur)]
