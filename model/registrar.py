import jdatetime
from sqlalchemy import Column, Integer, String
from extention import db
from datetime import datetime
import pytz

af_tz = pytz.timezone("Asia/Kabul")


class Registerar(db.Model):
    __tablename__ = "registerars"
    id = Column(Integer, primary_key=True, index=True)
    Business_Manager_id = db.Column(
        db.Integer,
        db.ForeignKey("Business_Manager.id"),
        nullable=False
    )
    date = Column(
        String(20),
        default=lambda: jdatetime.datetime.fromgregorian(
            datetime=datetime.now(af_tz)
        ).strftime("%Y-%m-%d")
    )
    Registrar_name = Column(String, nullable=True, index=True)
    Registrar_email = Column(String, nullable=True, index=True)
    password = Column(String, nullable=True, index=True)
    Business_Manager = db.relationship("Business_Manager", backref="registerars")