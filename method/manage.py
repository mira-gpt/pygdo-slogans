from gdo.core.GDT_Container import GDT_Container
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.table.MethodQueryTable import MethodQueryTable
from gdo.ui.GDT_Link import GDT_Link


class manage(MethodQueryTable):
    def gdo_user_permission(self):
        return 'staff'

    def gdo_table(self):
        return GDO_Slogan.table()

    def gdo_table_headers(self):
        return [self.gdo_table().column(name) for name in ('slogan_id', 'slogan_text', 'slogan_active')]

    def gdo_order_default(self):
        return 'slogan_id DESC'

    def render_slogan_id(self, field, slogan):
        return (GDT_Link().href(self.gdo_module().href('crud', f'&id={slogan.get_id()}'))
                .text('edit').icon('edit').render_html())

    def gdo_execute(self):
        create = GDT_Link().href(self.gdo_module().href('crud')).text('link_slogans_new').icon('add')
        return GDT_Container().vertical().add_field(create).add_field(super().gdo_execute())
