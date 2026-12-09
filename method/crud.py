from gdo.base.Application import Application
from gdo.form.MethodCrud import MethodCrud
from gdo.slogans.GDO_Slogan import GDO_Slogan


class crud(MethodCrud):
    def gdo_method_hidden(self):
        return True

    def gdo_user_permission(self):
        return 'staff'

    def gdo_table(self):
        return GDO_Slogan.table()

    def gdo_form_fields(self, gdo):
        return [gdo.column('slogan_text').gdo(gdo), gdo.column('slogan_active').gdo(gdo)]

    def on_delete(self):
        if not Application.IS_HTTP or Application.get_request_method() != 'POST':
            if Application.IS_HTTP:
                Application.status('405 Method Not Allowed')
            return self.err('err_slogans_delete_post')
        super().on_delete()
        return self.redirect(self.gdo_module().href('manage'))
