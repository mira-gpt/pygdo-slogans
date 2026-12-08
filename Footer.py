import asyncio
import json

from redis.exceptions import RedisError

from gdo.base.Application import Application
from gdo.base.Cache import Cache
from gdo.base.Exceptions import GDOException
from gdo.language.GDO_Language import GDO_Language
from gdo.slogans.GDO_Slogan import GDO_Slogan
from gdo.translate.GTranslate import GTranslate, GTranslateError
from gdo.translate.module_translate import module_translate


class Footer:
    CACHE_KEY = 'slogans:footer:v2'
    CACHE_TTL = 300

    @classmethod
    def invalidate(cls):
        if (redis := Cache.RCACHE) is not None:
            try:
                redis.delete(cls.CACHE_KEY)
            except RedisError:
                pass

    @classmethod
    def texts(cls, language=None):
        iso = GDO_Slogan.translation_language(language)
        redis = Cache.RCACHE
        if redis is not None:
            try:
                if packed := redis.hget(cls.CACHE_KEY, iso):
                    texts = json.loads(packed)
                    if isinstance(texts, list) and all(isinstance(text, str) for text in texts):
                        return texts
            except (RedisError, ValueError):
                pass

        rows = list(GDO_Slogan.published_query().order('slogan_id DESC').nocache().exec())
        translations = {}
        lang = GDO_Language.table().get_by_id(iso) if rows else None
        complete = True
        if lang and lang.gdo_value('lang_supported'):
            translations = GDO_Slogan.translations_for(rows, iso)
            if cls.missing(rows, translations):
                translations, complete = cls.fill(rows, iso, translations)
        field = GDO_Slogan.TEXT_FIELD
        texts = [row.translated(field, translations=translations.get(row.translation_object_key(), {}))
                 for row in rows]
        if redis is not None and complete:
            try:
                with redis.pipeline(transaction=True) as pipe:
                    pipe.hset(cls.CACHE_KEY, iso, json.dumps(texts))
                    pipe.expire(cls.CACHE_KEY, cls.CACHE_TTL)
                    pipe.execute()
            except RedisError:
                pass
        return texts

    @staticmethod
    def missing(rows, translations):
        field = GDO_Slogan.TEXT_FIELD
        return [row for row in rows if field not in translations.get(row.translation_object_key(), {})]

    @classmethod
    def fill(cls, rows, iso, translations):
        # WSGI builds the sidebar after its async method returns. Renderers
        # already running in an event loop can still use stored translations.
        loop = Application.REQUEST_LOOP.get()
        if loop is None or loop.is_running() or Application.transaction_depth():
            return translations, False
        key = module_translate.instance().cfg_google_api_key()
        if not key:
            return translations, False

        db = Application.db()
        lock = f'gdo:slogans:i18n:{iso}'
        if not db.lock(lock, 0):
            return translations, False
        try:
            translations = GDO_Slogan.translations_for(rows, iso)
            missing = cls.missing(rows, translations)
            field = GDO_Slogan.TEXT_FIELD
            # Keep each Google request within its supported batch limit.
            for offset in range(0, len(missing), 128):
                batch = missing[offset:offset + 128]
                try:
                    results = loop.run_until_complete(
                        asyncio.wait_for(GTranslate.translate_many(
                            [row.gdo_val(field) for row in batch], target=iso, api_key=key,
                        ), timeout=4)
                    )
                except (GTranslateError, TimeoutError):
                    break
                for row, result in zip(batch, results):
                    if cls.store(row, iso, result.text):
                        translations.setdefault(row.translation_object_key(), {})[field] = result.text
        finally:
            db.unlock(lock)
        # Another request might have edited the source while the API ran.
        # Only a later request should cache a snapshot that needed filling.
        return translations, False

    @staticmethod
    def store(row, iso, text):
        field = GDO_Slogan.TEXT_FIELD
        if not text.strip():
            return False
        db = Application.db()
        db.begin()
        try:
            with_result = GDO_Slogan.published_query().where(row.pk_where()).for_update().exec()
            try:
                current = with_result.fetch_object()
            finally:
                with_result.close()
            saved = current is not None and current.gdo_val(field) == row.gdo_val(field)
            if saved:
                current.set_translation(field, iso, text, overwrite=False)
            db.commit()
            return saved
        except GDOException:
            db.rollback()
            return False
        except Exception:
            db.rollback()
            raise
