import json

from redis.exceptions import RedisError

from gdo.base.Application import Application
from gdo.base.Cache import Cache
from gdo.base.GDO import GDO
from gdo.core.GDT_AutoInc import GDT_AutoInc
from gdo.core.GDT_Bool import GDT_Bool
from gdo.core.GDT_String import GDT_String


class GDO_Slogan(GDO):
    FOOTER_CACHE_KEY = 'slogans:footer:v1'
    FOOTER_CACHE_TTL = 300

    def gdo_columns(self):
        return [
            GDT_AutoInc('slogan_id'),
            GDT_String('slogan_seed_key').ascii().maxlen(64).unique().hidden(),
            GDT_String('slogan_text').minlen(1).maxlen(200).not_null(),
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
    def footer_texts(cls):
        redis = Cache.RCACHE
        if redis is not None:
            try:
                if (packed := redis.get(cls.FOOTER_CACHE_KEY)) is not None:
                    texts = json.loads(packed)
                    if isinstance(texts, list) and all(isinstance(text, str) for text in texts):
                        return texts
            except (RedisError, ValueError):
                pass
        result = cls.published_query().only_select('slogan_text').order('slogan_id DESC').exec(False)
        try:
            texts = result.fetch_column()
        finally:
            result.close()
        if redis is not None:
            try:
                redis.set(cls.FOOTER_CACHE_KEY, json.dumps(texts), ex=cls.FOOTER_CACHE_TTL)
            except RedisError:
                pass
        return texts

    @classmethod
    def invalidate_footer_cache(cls):
        if (redis := Cache.RCACHE) is not None:
            try:
                redis.delete(cls.FOOTER_CACHE_KEY)
            except RedisError:
                pass

    def gdo_after_create(self, gdo):
        if Application.transaction_depth():
            Application.defer_after_commit(self.invalidate_footer_cache)
        else:
            self.invalidate_footer_cache()

    gdo_after_update = gdo_after_create
    gdo_after_delete = gdo_after_create
