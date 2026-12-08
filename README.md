# pygdo-slogans

A PyGDO module for managing and displaying business slogans.

The public page (`slogans.all.html`) lists published slogans. Signed-in staff
can open **Slogans** in the right-hand menu to add, edit, publish, and unpublish
entries (`slogans.manage.html`).

Published slogans also appear in the page footer. The footer uses Redis when
available; changes invalidate its cache after the database commit.

Site installers can call `GDO_Slogan.seed(key, text)` with a stable key. Running
the seed again preserves any edits and the current publication state.
