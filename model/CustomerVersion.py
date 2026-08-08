from datetime import datetime
from extention import db


class CustomerVersion(db.Model):
    __tablename__ = "customer_versions"

    id = db.Column(db.Integer, primary_key=True)

    # این Version متعلق به کدام Customer است؟
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    # نسخه مخصوص همین Customer
    version_number = db.Column(
        db.Integer,
        nullable=False
    )

    # اطلاعات Customer در این Version
    data = db.Column(
        db.JSON,
        nullable=False
    )

    # Version قبلی همین Customer
    previous_version_id = db.Column(
        db.Integer,
        db.ForeignKey("customer_versions.id"),
        nullable=True
    )

    # Hash نسخه قبلی
    previous_hash = db.Column(
        db.String(64),
        nullable=True
    )

    # Hash همین Version
    current_hash = db.Column(
        db.String(64),
        nullable=False
    )

    # چه کسی تغییر را انجام داده؟
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("business_admins.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    customer = db.relationship(
        "Customer",
        backref=db.backref(
            "versions",
            lazy=True
        )
    )

    previous_version = db.relationship(
        "CustomerVersion",
        remote_side=[id],
        backref=db.backref(
            "next_version",
            uselist=False
        )
    )

    admin = db.relationship(
        "BusinessAdmin",
        backref=db.backref(
            "customer_versions",
            lazy=True
        )
    )

    __table_args__ = (
        db.UniqueConstraint(
            "customer_id",
            "version_number",
            name="uq_customer_version"
        ),
    )