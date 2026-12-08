from gdo.base.Render import Mode
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.table.MethodQueryTable import MethodQueryTable


class all(MethodQueryTable):
    def gdo_table(self):
        return GDO_Slogan.table()

    def gdo_table_headers(self):
        return [self.gdo_table().column('slogan_text')]

    def gdo_table_query(self):
        return GDO_Slogan.published_query()

    def gdo_order_default(self):
        return 'slogan_id DESC'

    def render_gdo(self, slogan, mode):
        if mode == Mode.render_json:
            return super().render_gdo(slogan, mode)
        return slogan.column('slogan_text').gdo(slogan).render(mode)
