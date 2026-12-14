# Contributing

**English** · [Español](CONTRIBUTING.es.md)

Thanks for helping. Questions and ideas go to
[Discussions](https://github.com/albercv/tsots/discussions); bugs and concrete
requests go to [Issues](https://github.com/albercv/tsots/issues). Write in
English or Spanish. We aim to answer new issues within one day.

## Set up

You need a Mac with Apple Silicon and macOS 13 or later.

```bash
git clone https://github.com/albercv/tsots.git
cd tsots
./instalar.command
QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q -m "not slow and not lenta"
```

`SIN_OLLAMA=1 ./instalar.command` skips the 6 GB language model, which most
changes do not need.

## Send a change

1. Fork, then branch off `develop`: `feature/...`, `fix/...` or `docs/...`.
2. Add a test for new behaviour and run the tests.
3. Open a pull request against **`develop`**. `main` only receives releases.
4. Describe what changes, why and how you checked it.

## Conventions

- Code, comments and GUI text are written in **Spanish**. Commit messages are
  in English.
- New or changed GUI strings need an English translation: run
  `lanzador/traducir.sh` and edit `locale/en/LC_MESSAGES/tsots.po`.
- A change in behaviour updates both `README.md` and `README.es.md`.
- Architecture notes: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

Looking for a first task? See the
[good first issues](https://github.com/albercv/tsots/labels/good%20first%20issue).

Contributions are licensed under [Apache-2.0](LICENSE).
