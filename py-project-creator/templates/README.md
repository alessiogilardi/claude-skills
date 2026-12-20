# __NAME__

__DESCRIPTION__

## Sviluppo

Servono [uv](https://docs.astral.sh/uv/) e `git`.

```bash
uv sync && uv run prek install                  # ambiente e hook git
uv run pytest -n auto                           # test
uv run ruff check && uv run ruff format --check && uv run pyright
uv run prek run --all-files --stage pre-push    # tutto quello che esegue la CI
```

Gli hook controllano il codice a ogni commit e lanciano anche i test a ogni push.

## Commit e versioni

Ogni messaggio di commit inizia con una gitmoji, che decide anche la versione successiva
(sotto la 1.0.0 una modifica incompatibile alza la minor):

| Gitmoji | Effetto |
|---|---|
| 💥 | major |
| ✨ | minor |
| 🐛 🚑️ 🩹 ⚡️ 🔒️ 📦 🔥 ⏪️ | patch |
| ♻️ 🚚 🏗️ 🏷️ 📝 ✅ 🔧 💄 💡 🌱 🎉 🔀 | nessuna nuova versione |

Un messaggio senza gitmoji viene rifiutato dall'hook `commit-msg`, così come il trailer
`Co-authored-by`.

## Rilasci

Un push su `main` è il rilascio: la CI controlla il codice, poi python-semantic-release sceglie
la versione dalle gitmoji dei commit dopo l'ultimo tag, rigenera `CHANGELOG.md`, crea il commit
`🔧 Release vX.Y.Z` con il tag e pubblica la GitHub Release con il wheel allegato.

Per vedere la versione che uscirebbe, senza rilasciare:

```bash
uvx --from python-semantic-release==10.7.0 semantic-release --noop version --print
```

`project.version`, `CHANGELOG.md`, la versione del progetto in `uv.lock` e i tag `v*` sono
gestiti dal rilascio: non vanno modificati a mano.

## Primo push

```bash
git remote add origin <url-del-repo>
git push -u origin main --follow-tags
```

Dependabot apre ogni mese le pull request per le GitHub Actions e per le librerie Python.
