from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from gdo.base.Application import Application
from gdo.base.Cache import Cache
from gdo.base.Render import Mode
from gdo.core.GDT_String import GDT_String
from gdo.form.GDT_Form import GDT_Form
from gdo.slogans.Footer import Footer, GDO_Language, GTranslate, module_translate
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.slogans.method.all import all as public_slogans
from gdo.slogans.method.crud import crud
from gdo.slogans.method.manage import manage
from gdo.slogans.module_slogans import module_slogans
from gdo.translate.GTranslate import GTranslateError, Translation


class SlogansTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(Application, 'get_mode', return_value=Mode.render_html))
        self.enterContext(patch.object(Application, 'get_lang_iso', return_value='de'))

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

    def test_existing_slogan_gets_delete_button_on_csrf_form(self):
        method = crud()
        form = GDT_Form()
        with patch.object(Application, 'IS_HTTP', True), \
             patch.object(method, 'crud_gdo', return_value=Mock()), \
             patch.object(method, 'gdo_form_fields', return_value=[]):
            method.gdo_create_form(form)
        self.assertIsNotNone(form.get_field('csrf'))
        self.assertEqual(['edit', 'delete'], [button.get_name() for button in form.actions()._fields])

    def test_delete_uses_crud_and_redirects_after_post(self):
        method = crud()
        slogan = Mock()
        with patch.object(Application, 'IS_HTTP', True), \
             patch.object(Application, 'get_request_method', return_value='GET') as request, \
             patch.object(Application, 'status') as status, \
             patch.object(method, 'crud_gdo', return_value=slogan), \
             patch.object(method, 'gdo_module') as module, \
             patch.object(method, 'msg'), patch.object(method, 'err') as err, \
             patch.object(method, 'get_form'), patch.object(method, 'redirect') as redirect:
            method.on_delete()
            status.assert_called_once_with('405 Method Not Allowed')
            err.assert_called_once_with('err_slogans_delete_post')
            slogan.delete.assert_not_called()
            request.return_value = 'POST'
            module.return_value.href.return_value = '/slogans.manage.html'
            method.on_delete()
        slogan.delete.assert_called_once_with()
        redirect.assert_called_once_with('/slogans.manage.html')

    def test_right_menu_only_for_signed_in_staff(self):
        module = module_slogans()
        for authenticated, staff in ((True, True), (True, False), (False, True)):
            user = Mock(is_authenticated=Mock(return_value=authenticated), is_staff=Mock(return_value=staff))
            page = Mock()
            with patch.object(Application, 'get_current_user', return_value=user), \
                 patch.object(GDO_Slogan, 'footer_texts', return_value=[]), \
                 patch.object(module, 'href', side_effect=lambda method: f'/slogans.{method}.html'):
                module.gdo_init_sidebar(page)
            page._left_bar.add_field.assert_not_called()
            if authenticated and staff:
                link = page._right_bar.add_field.call_args.args[0]
                self.assertEqual('/slogans.manage.html', link.get_href())
            else:
                page._right_bar.add_field.assert_not_called()

    def test_footer_shows_one_escaped_random_slogan_for_guests(self):
        page = Mock()
        module = module_slogans()
        with patch.object(Application, 'get_current_user', return_value=None), \
             patch.object(GDO_Slogan, 'footer_texts', return_value=['So geht Software heute', '<b>Test</b>']), \
             patch('gdo.slogans.module_slogans.choice', side_effect=lambda texts: texts[1]) as choose, \
             patch.object(module, 'href', return_value='/slogans.all.html'):
            module.gdo_init_sidebar(page)
        footer = page._bottom_bar.add_field.call_args.args[0]
        choose.assert_called_once_with(['So geht Software heute', '<b>Test</b>'])
        self.assertEqual('DE · &lt;b&gt;Test&lt;/b&gt;', footer.render_html())
        page._right_bar.add_field.assert_not_called()

    def test_footer_cache_hit_avoids_sql_and_writes_invalidate_after_commit(self):
        redis = Mock()
        redis.hget.return_value = b'[]'
        with patch.object(Cache, 'RCACHE', redis), patch.object(GDO_Slogan, 'published_query') as query, \
             patch.object(Application, 'transaction_depth', return_value=1), \
             patch.object(Application, 'defer_after_commit') as defer:
            self.assertEqual([], GDO_Slogan.footer_texts())
            redis.hget.assert_called_once_with(Footer.CACHE_KEY, 'de')
            query.assert_not_called()
            GDO_Slogan().gdo_after_update(None)
            redis.delete.assert_not_called()
            defer.call_args.args[0]()
            redis.delete.assert_called_once_with(Footer.CACHE_KEY)

    def test_editing_text_clears_its_translations_but_unpublishing_does_not(self):
        slogan = GDO_Slogan()
        with patch.object(slogan, 'translation_object_key', return_value='["42"]'), \
             patch.object(slogan, 'translation_table_id', return_value='8'), \
             patch.object(slogan, 'gdo_after_create'), \
             patch('gdo.slogans.GDO_Slogan.GDO_I18n.table') as table:
            slogan._dirty = ['slogan_active']
            slogan.gdo_after_update(None)
            table.assert_not_called()
            slogan._dirty = ['slogan_text']
            slogan.gdo_after_update(None)
            table.return_value.delete_by_vals.assert_called_once_with({
                'i18n_table': '8', 'i18n_object': '["42"]', 'i18n_field': 'slogan_text',
            })

    def test_supported_footer_fills_only_missing_and_unlocks_on_failure(self):
        import asyncio

        loop = asyncio.new_event_loop()
        self.addCleanup(loop.close)
        row = Mock(translation_object_key=Mock(return_value='["42"]'))
        row.gdo_val.return_value = 'Hallo'
        row.translated.side_effect = lambda field, translations: translations.get(field, 'Hallo')
        db = Mock(lock=Mock(return_value=True))
        with patch.object(Cache, 'RCACHE', None), \
             patch.object(Application, 'REQUEST_LOOP', Mock(get=Mock(return_value=loop))), \
             patch.object(Application, 'transaction_depth', return_value=0), \
             patch.object(Application, 'db', return_value=db), \
             patch.object(GDO_Slogan, 'published_query') as query, \
             patch.object(GDO_Slogan, 'translations_for') as existing, \
             patch.object(GDO_Language, 'table') as languages, \
             patch.object(module_translate, 'instance') as provider, \
             patch.object(GTranslate, 'translate_many', new_callable=AsyncMock) as translate, \
             patch.object(Footer, 'store', return_value=True) as store:
            query.return_value.order.return_value.nocache.return_value.exec.return_value = [row]
            languages.return_value.get_by_id.return_value.gdo_value.return_value = True
            provider.return_value.cfg_google_api_key.return_value = 'test'
            existing.side_effect = lambda *args: {}
            translate.return_value = [Translation('Hello', 'de')]
            self.assertEqual(['Hello'], Footer.texts('en'))
            translate.assert_awaited_once_with(['Hallo'], target='en', api_key='test')
            store.assert_called_once_with(row, 'en', 'Hello')
            db.lock.assert_called_once_with('gdo:slogans:i18n:en', 0)
            db.unlock.assert_called_once_with('gdo:slogans:i18n:en')

            existing.side_effect = None
            existing.return_value = {'["42"]': {'slogan_text': 'Stored'}}
            self.assertEqual(['Stored'], Footer.texts('en'))
            self.assertEqual(1, translate.await_count)

            existing.side_effect = lambda *args: {}
            translate.side_effect = GTranslateError('offline')
            self.assertEqual(['Hallo'], Footer.texts('en'))
            self.assertEqual(2, db.unlock.call_count)
            db.lock.return_value = False
            self.assertEqual(['Hallo'], Footer.texts('en'))
            self.assertEqual(2, translate.await_count)
            self.assertEqual(2, db.unlock.call_count)

            languages.return_value.get_by_id.return_value.gdo_value.return_value = False
            self.assertEqual(['Hallo'], Footer.texts('en'))
            self.assertEqual(3, db.lock.call_count)

    def test_changed_source_is_not_saved_after_translation_returns(self):
        snapshot, current = Mock(), Mock()
        snapshot.gdo_val.return_value = 'Old'
        current.gdo_val.return_value = 'New'
        with patch.object(Application, 'db') as db, patch.object(GDO_Slogan, 'published_query') as query:
            result = query.return_value.where.return_value.for_update.return_value.exec.return_value
            result.fetch_object.return_value = current
            self.assertFalse(Footer.store(snapshot, 'de', 'Alt'))
            current.set_translation.assert_not_called()
            result.close.assert_called_once_with()
            db.return_value.commit.assert_called_once_with()

    def test_slogan_uses_escaped_string_rendering(self):
        self.assertEqual('&lt;b&gt;Example&lt;/b&gt;', GDT_String().val('<b>Example</b>').render(Mode.render_html))
