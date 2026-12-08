# pygdo-slogans

A PyGDO module for managing and displaying business slogans.

The public page (`slogans.all.html`) lists published slogans. Signed-in staff
can open **Slogans** in the right-hand menu to add, edit, publish, and unpublish
entries (`slogans.manage.html`).

The footer shows one randomly selected published slogan in the current site language. For
supported site languages, the first request with missing translations uses
the `translate` module's configured Google Cloud key and saves the results
in the shared `language` module's i18n table. Only published slogan text
is sent to Google. A database lock allows one translation request per language
at a time; requests fall back to the original text if translation is unavailable.
Editing the original text clears its translations. The per-language Redis
footer cache is invalidated after changes commit.

Site installers can call `GDO_Slogan.seed(key, text)` with a stable key. Running
the seed again preserves any edits and the current publication state.
