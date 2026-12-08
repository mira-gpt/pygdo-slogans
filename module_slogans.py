from random import choice

from gdo.base.Application import Application
from gdo.base.GDO_Module import GDO_Module
from gdo.message.GDT_HTML import GDT_HTML
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.ui.GDT_Link import GDT_Link


class module_slogans(GDO_Module):
    def gdo_dependencies(self):
        return ['language', 'table', 'translate']

    def gdo_classes(self):
        return [GDO_Slogan]

    def gdo_init_sidebar(self, page):
        page._left_bar.add_field(GDT_Link().href(self.href('all')).text('mt_slogans_all'))
        language = Application.get_lang_iso()
        if texts := GDO_Slogan.footer_texts(language):
            page._bottom_bar.add_field(GDT_HTML().text(f'{language.upper()} · {choice(texts)}'))
        user = Application.get_current_user()
        if user and user.is_authenticated() and user.is_staff():
            page._right_bar.add_field(GDT_Link().href(self.href('manage')).text('module_slogans'))
