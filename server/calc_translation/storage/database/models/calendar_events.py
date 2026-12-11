from sqlalchemy import JSON, Boolean, Column, ForeignKey, Index, Text, false
from sqlalchemy.dialects.postgresql import JSONB

from calc_translation.storage.database.orm import Base
from .types import UTCDateTime


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (Index("idx_calendar_user_time", "user_id", "start_time"),)

    id = Column(Text, primary_key=True)
    user_id = Column(Text, ForeignKey("users.id", ondelete="CASCADE"))
    subject = Column(Text)
    body_content = Column(Text)
    start_time = Column(UTCDateTime())
    end_time = Column(UTCDateTime())
    location = Column(Text)
    join_url = Column(Text)
    web_link = Column(Text)
    organizer = Column(Text)
    is_cancelled = Column(Boolean, nullable=False, server_default=false())
    full_event_data = Column(JSON().with_variant(JSONB(), "postgresql"))
