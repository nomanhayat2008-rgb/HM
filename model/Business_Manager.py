import jdatetime
from sqlalchemy import Column, DateTime, Integer, String
from extention import db
from datetime import datetime
from sqlalchemy import Boolean
import pytz

af_tz = pytz.timezone("Asia/Kabul")


class Business_Manager(db.Model):
    __tablename__ = "Business_Managers"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(
        String(20),
        default=lambda: jdatetime.datetime.fromgregorian(
            datetime=datetime.now(af_tz)
        ).strftime("%Y-%m-%d")
    )
    Business_Manager_name = Column(String, nullable=True, index=True)
    Business_Manager_email = Column(String, nullable=True, index=True)
    Business_Manager_password = Column(String, nullable=True, index=True)
    is_verified = Column(
    Boolean,
    default=False
)
    verification_code = Column(String(6), nullable=True)
    code_expire = Column(DateTime, nullable=True)