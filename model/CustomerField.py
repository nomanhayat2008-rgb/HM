import jdatetime
from sqlalchemy import Column, DateTime, Integer, String
from extention import db
from datetime import datetime
from sqlalchemy import Boolean
import pytz

af_tz = pytz.timezone("Asia/Kabul")
class CustomerField(db.Model):
    __tablename__ = "customer_fields"

    id = db.Column(db.Integer, primary_key=True)

    business_admin_id = db.Column(
        db.Integer,
        db.ForeignKey("business_admins.id"),
        nullable=False,
        index=True
    )

    name = db.Column(db.String(100), nullable=False)

    field_type = db.Column(db.String(30), nullable=False)

    placeholder = db.Column(db.String(200))

    required = db.Column(db.Boolean, default=False)

    options = db.Column(db.JSON, nullable=True)

    position = db.Column(db.Integer, default=0)

    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    admin = db.relationship(
        "BusinessAdmin",
        backref=db.backref("custom_fields", lazy=True)
    )
    __table_args__ = (
    db.UniqueConstraint(
        "business_admin_id",
        "name",
        name="uq_admin_customer_field_name"
    ),
)
