from database.database import Base
from database.database import engine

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


def create_database():
    Base.metadata.create_all(bind=engine)
