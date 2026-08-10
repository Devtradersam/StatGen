from sqlalchemy import inspect, text

from app.database.database import Base, engine

import models.account
import models.transaction
import models.template
import models.ai_log
import models.rule
import models.profile
import models.event
import models.bank
import models.merchant
import models.settings
import models.prices


def create_database():
    Base.metadata.create_all(bind=engine)
    existing_tables = inspect(engine).get_table_names()

    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue

        existing_columns = {
            column["name"]
            for column in inspect(engine).get_columns(table.name)
        }
        missing_columns = [
            column
            for column in table.columns
            if column.name not in existing_columns and not column.primary_key
        ]

        if not missing_columns:
            continue

        with engine.begin() as connection:
            for column in missing_columns:
                column_type = column.type.compile(engine.dialect)
                connection.execute(text(
                    f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {column_type}'
                ))
