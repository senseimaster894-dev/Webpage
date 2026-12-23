from alembic import context
from flask import current_app

db = current_app.extensions["migrate"].db


def include_name(name, kind, parents):
    return kind != "table" or name in db.metadata.tables


settings = dict(target_metadata=db.metadata, include_name=include_name,
                version_table="haven_alembic_version", compare_type=True)


def run(**options):
    context.configure(**settings, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run(dialect_name=db.engine.dialect.name, literal_binds=True)
else:
    with db.engine.connect() as connection:
        run(connection=connection)
