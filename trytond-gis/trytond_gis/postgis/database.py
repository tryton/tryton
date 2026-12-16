# This file is part of trytond_gis.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.
import binascii
from functools import cache

from geomet import wkb
from psycopg.adapt import Dumper, Loader
from psycopg.pq import Format
from psycopg.types import TypeInfo

from trytond.backend.postgresql.database import Database as PGDatabase
from trytond.config import parse_uri
from trytond_gis import _GeoJSON


class GeometryBinaryLoader(Loader):
    format = Format.BINARY

    def load(self, data):
        return wkb.loads(binascii.a2b_hex(data))


class GeometryLoader(Loader):
    def load(self, data):
        return wkb.loads(binascii.a2b_hex(data))


class BaseGeometryBinaryDumper(Dumper):
    format = Format.BINARY

    def dump(self, obj):
        return wkb.dumps(obj)


class BaseGeometryDumper(Dumper):
    def dump(self, obj):
        return wkb.dumps(obj).encode()


class DatabaseMixin:

    @classmethod
    def create(cls, connection, database_name, template='template0'):
        super().create(connection, database_name, template=template)

        database = cls(database_name)
        with database.get_connection() as db_connection:
            cursor = db_connection.cursor()
            cursor.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        database.close()

    @classmethod
    def _connection_params(cls, name):
        params = super()._connection_params(name)
        uri = parse_uri(params['conninfo'])
        params['conninfo'] = uri._replace(scheme='postgresql').geturl()
        return params

    def get_connection(
            self, autocommit=False, readonly=False, statement_timeout=None):
        conn = super().get_connection(
            autocommit=autocommit, readonly=readonly,
            statement_timeout=statement_timeout)

        if not getattr(conn, '_tryton_postgis_geometry', False):
            if geometry_info := TypeInfo.fetch(conn, 'geometry'):
                geometry_info.register(conn)

                conn.adapters.register_loader(
                    geometry_info.oid, GeometryBinaryLoader)
                conn.adapters.register_loader(
                    geometry_info.oid, GeometryLoader)

                conn.adapters.register_dumper(
                    _GeoJSON, _make_dumper(geometry_info.oid))
                conn.adapters.register_dumper(
                    _GeoJSON, _make_binary_dumper(geometry_info.oid))

                conn._tryton_postgis_geometry = True

        return conn


class Database(DatabaseMixin, PGDatabase):
    pass


@cache
def _make_dumper(oid_in):
    class GeometryDumper(BaseGeometryDumper):
        oid = oid_in

    return GeometryDumper


@cache
def _make_binary_dumper(oid_in):
    class GeometryBinaryDumper(BaseGeometryBinaryDumper):
        oid = oid_in

    return GeometryBinaryDumper
