import hashlib
import json

from extention import db
from model.CustomerVersion import CustomerVersion


def create_hash(data, previous_hash=None):
    payload = {
        "data": data,
        "previous_hash": previous_hash
    }

    raw = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(raw).hexdigest()


def get_customer_data(customer):
    return {
        "name": customer.name,
        "address": customer.address,
        "number": customer.number
    }


def create_customer_version(customer, admin_id):

    data = get_customer_data(customer)

    last_version = (
        CustomerVersion.query
        .filter_by(customer_id=customer.id)
        .order_by(CustomerVersion.version_number.desc())
        .first()
    )

    # اولین Version
    if last_version is None:

        version_number = 1
        previous_version_id = None
        previous_hash = None

    else:

        # اگر اطلاعات فعلی دقیقاً با آخرین Version یکسان است،
        # Version جدید نساز
        if last_version.data == data:
            return last_version

        version_number = last_version.version_number + 1
        previous_version_id = last_version.id
        previous_hash = last_version.current_hash

    current_hash = create_hash(
        data,
        previous_hash
    )

    version = CustomerVersion(
        customer_id=customer.id,
        version_number=version_number,
        data=data,
        previous_version_id=previous_version_id,
        previous_hash=previous_hash,
        current_hash=current_hash,
        created_by=admin_id
    )

    db.session.add(version)

    customer.current_version = version_number

    return version