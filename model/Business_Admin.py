import jdatetime
from sqlalchemy import Column, DateTime, Integer, String
from extention import db
from datetime import datetime
from sqlalchemy import Boolean
import pytz

af_tz = pytz.timezone("Asia/Kabul")

class BusinessAdmin(db.Model):
    __tablename__ = "business_admins"

    id = db.Column(db.Integer, primary_key=True)

    business_manager_id = db.Column(
        db.Integer,
        db.ForeignKey("Business_Managers.id"),
        nullable=False
    )

    username = db.Column(db.String(100), nullable=False)

    email = db.Column(db.String(255), nullable=False)

    password_hash = db.Column(db.String(255), nullable=False)

    business_manager = db.relationship(
        "Business_Manager",
        backref=db.backref("admins", lazy=True)
    )