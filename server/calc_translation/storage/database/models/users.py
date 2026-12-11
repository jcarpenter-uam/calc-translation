from sqlalchemy import Boolean, Column, Text, false

from calc_translation.storage.database.orm import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Text, primary_key=True)
    name = Column(Text)
    email = Column(Text)
    language_code = Column(Text)
    is_admin = Column(Boolean, nullable=False, server_default=false())
    onboarding_tour_completed = Column(
        Boolean, nullable=False, server_default=false()
    )
