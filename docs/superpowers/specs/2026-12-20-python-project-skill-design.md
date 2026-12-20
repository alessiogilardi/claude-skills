# Design: skill `py-project-creator`

Stato: approvato.

## Intento
Una skill globale, versionata in `claude-skills`, che crea un nuovo progetto Python con la
configurazione migliore presa dai repo esistenti, senza ricopiarla a mano.

## Non obiettivi
- Allineare o aggiornare progetti esistenti.
- Codice iniziale, test di esempio, tipi di progetto (service, cron, cli, library).
- `deploy.toml`, hook di pywire, FastAPI, Telegram, coverage, licenza, test anti chat id.
- Creare il repo su GitHub o fare push.

## Approcci
- **A. Skill autonoma con file e script (scelta):** un solo repo, file sempre identici.
  Nessun aggiornamento dei progetti già creati.
- B. Skill + repo Copier: aggiornamenti con `copier update`, ma due repo da allineare.
- C. Solo istruzioni: semplice, ma i file variano da un progetto all'altro.

## Struttura
    py-project-creator/
      SKILL.md
      scripts/scaffold.py   # solo stdlib, lanciato con `uv run`
      templates/            # file del progetto generato
      tests/                # genera un progetto in una cartella temporanea e lo controlla

Nel resto di `claude-skills`:
- GitHub Action che lancia il test della skill quando la skill cambia.
- `docs` (e `.github`, se serve) in `$SKIP_DIRS` di `skills.ps1`.
- README e CLAUDE.md aggiornati con la nuova skill.
- Installazione: copia manuale in `~/.claude-personal/skills/py-project-creator`.

## Flusso
1. Chiede nome, descrizione e versione Python (default 3.15).
2. Legge autore ed email da `git config` e chiede conferma; se mancano, li chiede.
   Non modifica il git config.
3. Cartella: se quella corrente è vuota il progetto nasce lì, altrimenti in una sottocartella
   col nome del progetto. Una cartella indicata dall'utente deve esistere già.
4. Genera i file, `uv lock` e `uv sync`, `git init` su `main`, installa gli hook,
   lancia tutti i controlli.
5. Primo commit `🎉 Initial commit` e tag annotato `v0.0.0`.
6. Indica i passi per creare il repo su GitHub e fare push (anche del tag).

## Progetto generato
- `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`
- `src/<pacchetto>/__init__.py` vuoto; nessun test
- `README.md` in italiano; `CLAUDE.md` in inglese (comandi, convenzioni, release)
- `.pre-commit-config.yaml`, `.github/workflows/{ci,release}.yml`, `.github/dependabot.yml`
- `templates/` del changelog

### `.gitignore`
Il più curato tra quelli dei repo di `Home`: Python e uv, file `.env` e `*.local.yaml` (si
tiene `example.env`), log, `.superpowers/`, JetBrains, VS Code, macOS, Windows, Linux.

### Qualità
- ruff: righe da 100; `E F I UP B SIM ASYNC C4 PT PTH RUF`
- pyright strict su `src`; pytest con pytest-xdist
- prek al commit: whitespace, fine file, yaml, toml, ruff check, ruff format, pyright
- al push anche pytest; "nessun test trovato" (exit 5) è accettato
- commit-msg: richiede un gitmoji (ammessi i merge e i revert generati da git) e rifiuta
  `Co-authored-by`

### CI/CD
- CI: `uv sync --locked`, gli stessi hook del push, `uv build`.
- Release al push su `main`: python-semantic-release con parser a emoji, changelog rigenerato,
  `uv.lock` aggiornato nel commit di release, tag, GitHub Release con il wheel sempre allegato.
  Sotto 1.0.0 una breaking change alza la minor.
- Actions pinnate a SHA.
- Dependabot mensile: Actions (`🔧`), dipendenze runtime (`📦`, patch release), dipendenze di
  sviluppo (`🔧`, nessuna release). Una pull request per aggiornamento: i gruppi per
  `dependency-type` non sono documentati per `uv`, quindi non sono usati.

## Manutenzione
Le versioni scritte nel template si aggiornano solo su richiesta, tramite la skill.

## Scelte lasciate a chi implementa (mie, correggibili)
- Contano come cartella vuota anche quelle con solo `.DS_Store` o `.idea/`.
- Se la sottocartella di destinazione esiste e non è vuota, la skill si ferma.
- Il nome è in kebab-case; il pacchetto è lo stesso nome in snake_case.
- `🔀` è ammesso dal hook e dal parser, senza effetto sulla versione.
- Da verificare: che Dependabot per `uv` supporti prefissi diversi per runtime e sviluppo.
  Se no, gruppi e prefisso vanno rivisti prima di implementare quel punto.
