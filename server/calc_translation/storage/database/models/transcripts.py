from sqlalchemy import Column, ForeignKey, Integer, Text, UniqueConstraint, text

from calc_translation.storage.database.orm import Base
from .types import UTCDateTime


class Transcript(Base):
    __tablename__ = "transcripts"
    __table_args__ = (
        UniqueConstraint("meeting_id", "language_code", name="uq_transcripts_meeting_language"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    meeting_id = Column(Text, ForeignKey("meetings.id", ondelete="CASCADE"))
    language_code = Column(Text, nullable=False)
    file_name = Column(Text, nullable=False)
    creation_date = Column(UTCDateTime(), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
