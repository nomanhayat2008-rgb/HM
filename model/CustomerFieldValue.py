import jdatetime
from sqlalchemy import Column, DateTime, Integer, String
from extention import db
from datetime import datetime
from sqlalchemy import Boolean
import pytz

af_tz = pytz.timezone("Asia/Kabul")
class CustomerFieldValue(db.Model):
    __tablename__ = "customer_field_values"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    field_id = db.Column(
        db.Integer,
        db.ForeignKey("customer_fields.id"),
        nullable=False
    )

    value = db.Column(db.Text, nullable=True)

    customer = db.relationship(
        "Customer",
        backref=db.backref("custom_field_values", lazy=True)
    )

    field = db.relationship("CustomerField")

    __table_args__ = (
        db.UniqueConstraint(
            "customer_id",
            "field_id",
            name="uq_customer_custom_field"
        ),
    )