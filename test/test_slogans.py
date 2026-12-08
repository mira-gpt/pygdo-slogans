from unittest import TestCase
from unittest.mock import Mock, patch

from gdo.base.Application import Application
from gdo.base.Cache import Cache
from gdo.base.Render import Mode
from gdo.core.GDT_String import GDT_String
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.slogans.method.all import all as public_slogans
from gdo.slogans.method.crud import crud
from gdo.slogans.method.manage import manage
from gdo.slogans.module_slogans import module_slogans


class SlogansTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(Application, 'get_mode', return_value=Mode.render_html))

    def test_seed_inserts_once_and_preserves_existing_row(self):
        with patch.object(GDO_Slogan, 'table') as table, patch.object(GDO_Slogan, 'blank') as blank:
            edited = object()
            table.return_value.get_by_vals.side_effect = [None, edited]
            GDO_Slogan.seed('mogwai-software-today', 'So geht Software heute')
            self.assertIs(edited, GDO_Slogan.seed('mogwai-software-today', 'A different default'))
        blank.assert_called_once_with({'slogan_seed_key': 'mogwai-software-today',
                                       'slogan_text': 'So geht Software heute', 'slogan_active': '1'})
        blank.return_value.insert.assert_called_once_with()

    def test_public_query_filters_out_unpublished_rows(self):
        with patch.object(GDO_Slogan, 'table') as table:
            public_slogans().gdo_table_query()
            manage().gdo_table_query()
        table.return_value.select.return_value.where.assert_called_once_with('slogan_active=1')

    def test_staff_methods_require_permission_and_only_edit_public_fields(self):
        guest = Mock(is_system=Mock(return_value=False), is_authenticated=Mock(return_value=False))
        for method in (crud(), manage()):
            self.assertEqual('staff', method.gdo_user_permission())
            self.assertFalse(method.has_permission(guest, display_error=False))
        row = Mock()
        crud().gdo_form_fields(row)
        self.assertEqual(['slogan_text', 'slogan_active'], [call.args[0] for call in row.column.call_args_list])
        self.assertFalse(crud().feature_delete())

    def test_right_menu_only_for_signed_in_staff(self):
        module = module_slogans()
        for authenticated, staff in ((True, True), (True, False), (False, True)):
            user = Mock(is_authenticated=Mock(return_value=authenticated), is_staff=Mock(return_value=staff))
            page = Mock()
            with patch.object(Application, 'get_current_user', return_value=user), \
                 patch.object(GDO_Slogan, 'footer_texts', return_value=[]), \
                 patch.object(module, 'href', side_effect=lambda method: f'/slogans.{method}.html'):
                module.gdo_init_sidebar(page)
            public = page._left_bar.add_field.call_args.args[0]
            self.assertEqual('/slogans.all.html', public.get_href())
            if authenticated and staff:
                link = page._right_bar.add_field.call_args.args[0]
                self.assertEqual('/slogans.manage.html', link.get_href())
            else:
                page._right_bar.add_field.assert_not_called()

    def test_footer_shows_escaped_published_slogans_for_guests(self):
        page = Mock()
        module = module_slogans()
        with patch.object(Application, 'get_current_user', return_value=None), \
             patch.object(GDO_Slogan, 'footer_texts', return_value=['So geht Software heute', '<b>Test</b>']), \
             patch.object(module, 'href', return_value='/slogans.all.html'):
            module.gdo_init_sidebar(page)
        footer = page._bottom_bar.add_field.call_args.args[0]
        self.assertEqual('So geht Software heute · &lt;b&gt;Test&lt;/b&gt;', footer.render_html())
        page._right_bar.add_field.assert_not_called()

    def test_footer_cache_hit_avoids_sql_and_writes_invalidate_after_commit(self):
        redis = Mock()
        redis.get.return_value = b'[]'
        with patch.object(Cache, 'RCACHE', redis), patch.object(GDO_Slogan, 'published_query') as query, \
             patch.object(Application, 'transaction_depth', return_value=1), \
             patch.object(Application, 'defer_after_commit') as defer:
            self.assertEqual([], GDO_Slogan.footer_texts())
            query.assert_not_called()
            GDO_Slogan().gdo_after_update(None)
            redis.delete.assert_not_called()
            defer.call_args.args[0]()
            redis.delete.assert_called_once_with(GDO_Slogan.FOOTER_CACHE_KEY)

    def test_slogan_uses_escaped_string_rendering(self):
        self.assertEqual('&lt;b&gt;Example&lt;/b&gt;', GDT_String().val('<b>Example</b>').render(Mode.render_html))
