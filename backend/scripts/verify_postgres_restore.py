"""Compare a frozen PostgreSQL source and an isolated restore without writing to either."""
import hashlib
import json
import os

from sqlalchemy import MetaData, Table, create_engine, inspect, literal_column, select, text
from sqlalchemy.engine import make_url


def manifest(connection):
    connection.execute(text("SET TRANSACTION READ ONLY"))
    connection.execute(text("SET LOCAL statement_timeout = '60s'"))
    connection.execute(text("SET LOCAL TIME ZONE 'UTC'"))
    inspector = inspect(connection)
    metadata = MetaData()
    result = {}
    for name in inspector.get_table_names(schema="public"):
        table = metadata.tables.get(f"public.{name}")
        if table is None:
            table = Table(name, metadata, schema="public", autoload_with=connection)
        row_json = literal_column('row_to_json(row_data)::text COLLATE "C"')
        rows = select(row_json).select_from(table.alias("row_data")).order_by(row_json).execution_options(yield_per=500)
        digest = hashlib.sha256()
        count = 0
        with connection.execute(rows) as stream:
            for row in stream:
                digest.update(row[0].encode("utf-8") + b"\n")
                count += 1
        result[name] = {
            "rows": count,
            "sha256": digest.hexdigest(),
            "columns": [(column.name, str(column.type), column.nullable,
                         str(column.server_default.arg) if column.server_default else None)
                        for column in table.columns],
            "primary_key": inspector.get_pk_constraint(name, schema="public")["constrained_columns"],
        }
    return result


def read_manifest(url):
    engine = create_engine(url, isolation_level="REPEATABLE READ", connect_args={"connect_timeout": 10})
    try:
        with engine.begin() as connection:
            return manifest(connection)
    finally:
        engine.dispose()


def main():
    try:
        source, target = [make_url(os.environ[key]) for key in
                          ("BACKUP_SOURCE_DATABASE_URL", "RESTORED_DATABASE_URL")]
        if source.get_backend_name() != "postgresql" or target.get_backend_name() != "postgresql":
            raise ValueError("PostgreSQL required")
        if (source.host, source.port or 5432, source.database) == (target.host, target.port or 5432, target.database):
            raise ValueError("Separate databases required")
        expected, restored = read_manifest(source), read_manifest(target)
        if not expected:
            raise ValueError("Empty source schema")
        mismatches = sorted(name for name in expected.keys() | restored.keys()
                            if expected.get(name) != restored.get(name))
        print(json.dumps({"tables_compared": len(expected), "mismatched_tables": mismatches}))
        return int(bool(mismatches))
    except Exception as exc:
        print(json.dumps({"status": "comparison_failed", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
