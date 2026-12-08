from gdo.base.Application import Application
from gdo.base.GDO import GDO
from gdo.core.GDT_AutoInc import GDT_AutoInc
from gdo.core.GDT_Bool import GDT_Bool
from gdo.core.GDT_String import GDT_String
from gdo.language.GDO_I18n import GDO_I18n
from gdo.language.GDT_I18n import GDT_I18n
from gdo.language.WithTranslation import WithTranslation


class GDO_Slogan(WithTranslation, GDO):
    TEXT_FIELD = 'slogan_text'

    def gdo_columns(self):
        return [
            GDT_AutoInc('slogan_id'),
            GDT_String('slogan_seed_key').ascii().maxlen(64).unique().hidden(),
            GDT_I18n(self.TEXT_FIELD).minlen(1).maxlen(200).not_null(),
            GDT_Bool('slogan_active').not_null().initial('1'),
        ]

    @classmethod
    def seed(cls, key: str, text: str):
        identity = {'slogan_seed_key': key}
        table = cls.table()
        if existing := table.get_by_vals(identity):
            return existing
        return cls.blank({**identity, 'slogan_text': text, 'slogan_active': '1'}).insert()

    @classmethod
    def published_query(cls):
        return cls.table().select().where('slogan_active=1')

    @classmethod
    def footer_texts(cls, language=None):
        from gdo.slogans.Footer import Footer

        return Footer.texts(language)

    def gdo_after_create(self, gdo):
        from gdo.slogans.Footer import Footer

        if Application.transaction_depth():
            Application.defer_after_commit(Footer.invalidate)
        else:
            Footer.invalidate()

    def gdo_after_update(self, gdo):
        if self._all_dirty or self.TEXT_FIELD in self._dirty:
            if table_id := self.translation_table_id():
                GDO_I18n.table().delete_by_vals({
                    'i18n_table': table_id,
                    'i18n_object': self.translation_object_key(),
                    'i18n_field': self.TEXT_FIELD,
                })
        self.gdo_after_create(gdo)

    def gdo_after_delete(self, gdo):
        super().gdo_after_delete(gdo)
        self.gdo_after_create(gdo)
