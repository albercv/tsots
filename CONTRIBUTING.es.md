# Cómo contribuir

[English](CONTRIBUTING.md) · **Español**

Gracias por ayudar. Las preguntas e ideas van a
[Discussions](https://github.com/albercv/tsots/discussions); los fallos y las
peticiones concretas, a [Issues](https://github.com/albercv/tsots/issues).
Escribe en español o en inglés. Intentamos responder a las incidencias nuevas
en menos de un día.

## Preparar el entorno

Necesitas un Mac con Apple Silicon y macOS 13 o posterior.

```bash
git clone https://github.com/albercv/tsots.git
cd tsots
./instalar.command
QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q -m "not slow and not lenta"
```

`SIN_OLLAMA=1 ./instalar.command` se salta el modelo de lenguaje de 6 GB, que
la mayoría de cambios no necesita.

## Enviar un cambio

1. Haz un fork y crea una rama desde `develop`: `feature/...`, `fix/...` o
   `docs/...`.
2. Añade un test del comportamiento nuevo y ejecuta los tests.
3. Abre una pull request contra **`develop`**. `main` solo recibe versiones.
4. Explica qué cambia, por qué y cómo lo has comprobado.

## Convenciones

- El código, los comentarios y los textos de la interfaz van en **español**.
  Los mensajes de commit, en inglés.
- Todo texto nuevo de la interfaz necesita su traducción al inglés: ejecuta
  `lanzador/traducir.sh` y edita `locale/en/LC_MESSAGES/tsots.po`.
- Un cambio de comportamiento actualiza `README.md` y `README.es.md`.
- Notas de arquitectura: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (en
  inglés).

¿Buscas una primera tarea? Mira las
[good first issues](https://github.com/albercv/tsots/labels/good%20first%20issue).

Las contribuciones se publican bajo la licencia [Apache-2.0](LICENSE).
