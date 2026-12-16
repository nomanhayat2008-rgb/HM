import jdatetime
from sqlalchemy import Column, DateTime, Integer, String
from extention import db
from datetime import datetime
from sqlalchemy import Boolean
import pytz

af_tz = pytz.timezone("Asia/Kabul")
class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)

    business_admin_id = db.Column(
        db.Integer,
        db.ForeignKey("business_admins.id"),
        nullable=False
    )

    name = db.Column(db.String(150), nullable=False)

    address = db.Column(db.String(255))

    number = db.Column(db.String(50))
    price = db.Column(
    db.Numeric(12, 2),
    nullable=False,
    default=0
    )

    current_version = db.Column(
        db.Integer,
        nullable=False,
        default=1
    )

    business_admin = db.relationship(
        "BusinessAdmin",
        backref=db.backref("customers", lazy=True)
    )