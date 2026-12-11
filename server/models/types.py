"""Database defaults that keep the deployed PostgreSQL schema unchanged."""

from datetime import timezone

from sqlalchemy import DateTime, String, TypeDecorator
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import ColumnElement


class UTCDateTime(TypeDecorator):
    """Keep UTC offsets in API values even though SQLite stores naive timestamps."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if dialect.name == "sqlite" and value is not None and value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if dialect.name == "sqlite" and value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class EmptyTextList(ColumnElement):
    type = String()
    inherit_cache = True


@compiles(EmptyTextList)
def _empty_json_list(_element, _compiler, **_kwargs):
    return "'[]'"


@compiles(EmptyTextList, "postgresql")
def _empty_array(_element, _compiler, **_kwargs):
    return "'{}'"


class TenantConfigId(ColumnElement):
    type = String()
    inherit_cache = True


@compiles(TenantConfigId, "postgresql")
def _postgres_uuid(_element, _compiler, **_kwargs):
    return "gen_random_uuid()"


@compiles(TenantConfigId, "sqlite")
def _sqlite_uuid(_element, _compiler, **_kwargs):
    return "lower(hex(randomblob(16)))"
