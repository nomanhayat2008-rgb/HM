import os
import json
from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    session,
    request,
    redirect,
    render_template,
    url_for,
    flash,
    current_app,
    make_response
)

import random

from extention import db, mail

from model.Business_Manager import Business_Manager
from model.Business_Admin import BusinessAdmin
from model.Customer import Customer
from model.CustomerVersion import CustomerVersion
from model.CustomerField import CustomerField
from model.CustomerFieldValue import CustomerFieldValue

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from email_validator import (
    validate_email,
    EmailNotValidError
)

from flask_mail import Message
from utils.versioning import create_hash
IMG_PATH = os.path.join('static', 'prof')
os.makedirs(IMG_PATH, exist_ok=True)

app = Blueprint("Business_Manager", __name__)


# =========================================
# Authentication Middleware
# =========================================

@app.before_request
def before_request():

    if request.endpoint is None:
        return

    public_routes = [
        "Business_Manager.Business_Manager_login",
        "Business_Manager.verify",
        "Business_Manager.Business_admin_login",
        "static"
    ]

    if request.endpoint in public_routes:
        return

    # صفحه‌ای که هم Manager و هم Admin اجازه مشاهده آن را دارند
    if request.endpoint == "Business_Manager.Business_admin_page":

        if not (
            session.get("business_admin_id")
            or session.get("Business_Manager_login")
        ):
            flash("ابتدا وارد حساب شوید.", "error")
            return redirect(
                url_for("Business_Manager.Business_admin_login")
            )

        return

    # تمام عملیات مربوط به Admin باید با حساب خود Admin انجام شود
    admin_routes = [
        "Business_Manager.edit_customer",
        "Business_Manager.customer_fields_page",
        "Business_Manager.add_customer_field",
        "Business_Manager.edit_customer_field",
        "Business_Manager.deactivate_customer_field",
        "Business_Manager.restore_customer_field",
        "Business_Manager.Business_admin_page",
        "Business_Manager.add_customer",
        "Business_Manager.customers_page",
        "Business_Manager.customer_details"
    ]

    if request.endpoint in admin_routes:

        if not session.get("business_admin_id"):
            flash("ابتدا وارد حساب Admin شوید.", "error")
            return redirect(
                url_for("Business_Manager.Business_admin_login")
            )

        return

    # صفحات Business Manager
    if not session.get("Business_Manager_login"):
        flash("ابتدا وارد حساب خود شوید.", "error")
        return redirect(
            url_for("Business_Manager.Business_Manager_login")
        )

# =========================================
# Business Manager Login / Register
# =========================================

@app.route("/Business_Manager/login", methods=["GET", "POST"])
def Business_Manager_login():

    if request.method == "GET":
        saved_email = request.cookies.get("bm_login_email", "")
        return render_template(
            "Business_Manager/login.html",
            saved_email=saved_email
        )

    login = request.form.get("login", "").strip()

    name = request.form.get("Business_Manager_name", "").strip()
    email = request.form.get("Business_Manager_email", "").strip().lower()
    password = request.form.get("password", "").strip()

    if not email or not password:
        flash("ایمیل و رمز عبور ضروری است.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    try:
        email = validate_email(email).normalized
    except EmailNotValidError:
        flash("ایمیل معتبر نیست.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    # LOGIN
    if login == "1":
        bm = Business_Manager.query.filter_by(
            Business_Manager_email=email
        ).first()

        if bm is None:
            flash("حساب پیدا نشد.", "error")
            return redirect(url_for("Business_Manager.Business_Manager_login"))

        if not check_password_hash(bm.Business_Manager_password, password):
            flash("رمز عبور اشتباه است.", "error")
            return redirect(url_for("Business_Manager.Business_Manager_login"))

        if not bm.is_verified:
            session["verify_email"] = email
            flash("ابتدا ایمیل خود را تایید کنید.", "error")
            return redirect(url_for("Business_Manager.verify"))

        # کلیدهای نشست دیگر نقش‌ها را پاک نکن؛ تب‌های مرورگر نشست مشترک دارند.
        session["Business_Manager_login"] = bm.id
        session.permanent = False

        flash("ورود موفق.", "success")

        response = make_response(
            redirect(url_for("Business_Manager.Business_Manager_page"))
        )
        response.set_cookie(
            "bm_login_email",
            email,
            max_age=31536000,  # یک سال
            httponly=True,
            samesite="Lax",
            path="/"
        )
        return response

    # REGISTER
    if not name:
        flash("نام کاربری ضروری است.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    if len(password) < 8:
        flash("رمز عبور باید حداقل ۸ حرف باشد.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    user = Business_Manager.query.filter(
        (Business_Manager.Business_Manager_email == email) |
        (Business_Manager.Business_Manager_name == name)
    ).first()

    if user:
        flash("ایمیل یا نام کاربری قبلاً ثبت شده است.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    code = str(random.randint(100000, 999999))

    bm = Business_Manager(
        Business_Manager_name=name,
        Business_Manager_email=email,
        Business_Manager_password=generate_password_hash(password),
        verification_code=code,
        is_verified=False
    )

    db.session.add(bm)
    db.session.commit()

    try:
        send_verify_email(email, code)
    except Exception:
        db.session.delete(bm)
        db.session.commit()
        current_app.logger.exception("Verification email failed")
        flash("ارسال ایمیل با مشکل مواجه شد.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    session["verify_email"] = email
    return redirect(url_for("Business_Manager.verify"))


# =========================================
# Send Verification Email
# =========================================

def send_verify_email(email, code):

    msg = Message(
        "Verification Code",
        sender=current_app.config["MAIL_USERNAME"],
        recipients=[email]
    )

    msg.body = f"""
سلام

کد تایید حساب شما:

{code}

این کد را در صفحه Verification وارد کنید.
"""

    mail.send(msg)


# =========================================
# Verify Email
# =========================================

@app.route("/Business_Manager/verify", methods=["GET", "POST"])
def verify():

    email = session.get("verify_email")

    if not email:

        flash("ابتدا ثبت نام کنید.", "error")

        return redirect(
            url_for("Business_Manager.Business_Manager_login")
        )

    bm = Business_Manager.query.filter_by(
        Business_Manager_email=email
    ).first()

    if bm is None:

        session.pop("verify_email", None)

        return redirect(
            url_for("Business_Manager.Business_Manager_login")
        )

    if request.method == "POST":

        code = request.form.get("code", "").strip()

        if code == bm.verification_code:

            bm.is_verified = True
            bm.verification_code = None

            db.session.commit()

            # فقط اطلاعات تایید را حذف کن؛ نشست Admin نباید پاک شود.
            session.pop("verify_email", None)
            session["Business_Manager_login"] = bm.id
            session.permanent = False

            flash("حساب شما تایید شد.", "success")

            response = make_response(
                redirect(url_for("Business_Manager.Business_Manager_page"))
            )
            response.set_cookie(
                "bm_login_email",
                bm.Business_Manager_email,
                max_age=31536000,
                httponly=True,
                samesite="Lax",
                path="/"
            )
            return response

        flash("کد تایید اشتباه است.", "error")

    return render_template(
        "Business_Manager/verify.html"
    )
@app.route("/Business_Manager/upload_img", methods=["GET", "POST"])
def uploadimg():

    if request.method == "POST":

        file = request.files.get("image")

        bm_id = session.get("Business_Manager_login")
        bm = Business_Manager.query.get_or_404(bm_id)

        if file and file.filename:

            os.makedirs(IMG_PATH, exist_ok=True)

            file.save(
                os.path.join(
                    IMG_PATH,
                    f'{bm.Business_Manager_name}.jpg'
                )
            )

            return redirect(url_for("Business_Manager.Business_Manager_page"))

    return render_template("Business_Manager/upload_img.html")


# =========================================
# Business Manager Page
# =========================================

@app.route("/Business_Manager/page")
def Business_Manager_page():
    file = request.files.get("image")
   
    
    bm_id = session.get("Business_Manager_login")

    bm = Business_Manager.query.get_or_404(bm_id)

    admins = BusinessAdmin.query.filter_by(
        business_manager_id=bm.id
    ).all()
    return render_template(
        "Business_Manager/page.html",
        bm=bm,
        admins=admins
    )


# =========================================
# Add Admin
# =========================================

@app.route(
    "/Business_Manager/add_admin/<int:id>",
    methods=["GET", "POST"]
)
def Business_Manager_add_admin(id):

    bm_id = session.get("Business_Manager_login")

    if bm_id != id:

        flash("اجازه دسترسی ندارید.", "error")

        return redirect(
            url_for("Business_Manager.Business_Manager_page")
        )

    bm = Business_Manager.query.get_or_404(id)

    if request.method == "GET":

        return render_template(
            "Business_Manager/add_admin.html",
            bm=bm
        )

    username = request.form.get(
        "username", ""
    ).strip()

    email = request.form.get(
        "email", ""
    ).strip().lower()

    password = request.form.get(
        "password", ""
    ).strip()

    if not username or not email or not password:

        flash("تمام فیلدها ضروری است.", "error")

        return redirect(
            url_for(
                "Business_Manager.Business_Manager_add_admin",
                id=bm.id
            )
        )

    try:

        email = validate_email(email).normalized

    except EmailNotValidError:

        flash("ایمیل معتبر نیست.", "error")

        return redirect(
            url_for(
                "Business_Manager.Business_Manager_add_admin",
                id=bm.id
            )
        )

    if len(password) < 8:

        flash("رمز عبور باید حداقل ۸ حرف باشد.", "error")

        return redirect(
            url_for(
                "Business_Manager.Business_Manager_add_admin",
                id=bm.id
            )
        )

    existing = BusinessAdmin.query.filter(
        BusinessAdmin.business_manager_id == bm.id,
        (
            (BusinessAdmin.username == username) |
            (BusinessAdmin.email == email)
        )
    ).first()

    if existing:

        flash("نام کاربری یا ایمیل قبلاً ثبت شده است.", "error")

        return redirect(
            url_for(
                "Business_Manager.Business_Manager_add_admin",
                id=bm.id
            )
        )

    ba = BusinessAdmin(
        business_manager_id=bm.id,
        username=username,
        email=email,
        password_hash=generate_password_hash(password)
    )

    db.session.add(ba)
    db.session.commit()

    flash("Admin موفقانه اضافه شد.", "success")

    return redirect(
        url_for("Business_Manager.Business_Manager_page")
    )


# =========================================
# Admin Login
# =========================================

@app.route(
    "/Business_Manager/admin_login",
    methods=["GET", "POST"]
)
def Business_admin_login():

    if request.method == "GET":
        saved_username = request.cookies.get("admin_username", "")
        saved_email = request.cookies.get("admin_email", "")
        saved_m_id = request.cookies.get("admin_m_id", "")

        return render_template(
            "Businessadmin/login.html",
            saved_username=saved_username,
            saved_email=saved_email,
            saved_m_id=saved_m_id
        )

    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "").strip()
    m_id = request.form.get("m_id", "").strip()

    if not all([username, email, password, m_id]):
        flash("تمام فیلدها ضروری است.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    try:
        email = validate_email(email).normalized
        m_id = int(m_id)
    except (EmailNotValidError, ValueError):
        flash("اطلاعات وارد شده معتبر نیست.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    bm = Business_Manager.query.get(m_id)
    if bm is None:
        flash("Business Manager پیدا نشد.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    ba = BusinessAdmin.query.filter_by(
        business_manager_id=bm.id,
        username=username,
        email=email
    ).first()

    if ba is None:
        flash("اطلاعات Admin اشتباه است.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    if not check_password_hash(ba.password_hash, password):
        flash("رمز عبور اشتباه است.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    # نشست Business Manager را پاک نکن؛ هر دو نقش می‌توانند در دو تب فعال باشند.
    session["business_admin_id"] = ba.id
    session.permanent = False

    flash("ورود موفق.", "success")

    response = make_response(
        redirect(url_for("Business_Manager.Business_admin_page",id=ba.id))
    )

    cookie_options = {
        "max_age": 31536000,  # یک سال
        "httponly": True,
        "samesite": "Lax",
        "path": "/"
    }

    response.set_cookie("admin_username", username, **cookie_options)
    response.set_cookie("admin_email", email, **cookie_options)
    response.set_cookie("admin_m_id", str(bm.id), **cookie_options)

    return response


# =========================================
# Admin Page
# =========================================

@app.route("/Business_Manager/admin_page/<int:id>")
def Business_admin_page(id):

    admin_id = session.get("business_admin_id")
    manager_id = session.get("Business_Manager_login")

    admin = BusinessAdmin.query.get_or_404(id)

    # اگر با حساب Admin وارد شده
    if admin_id:

        if admin_id != admin.id:
            flash("اجازه دسترسی ندارید.", "error")
            return redirect(
                url_for("Business_Manager.Business_admin_login")
            )

        return render_template(
            "Businessadmin/page.html",
            admin=admin
        )

    # اگر با حساب Business Manager وارد شده
    if manager_id:

        if admin.business_manager_id != manager_id:
            flash("این Admin متعلق به حساب شما نیست.", "error")
            return redirect(
                url_for("Business_Manager.Business_Manager_page")
            )

        return render_template(
            "Businessadmin/page.html",
            admin=admin
        )

    return redirect(
        url_for("Business_Manager.Business_admin_login")
    )

# =========================================
# Create Customer Version
# =========================================

def create_customer_version(customer, admin_id):
    custom_values = {}

    values = CustomerFieldValue.query.filter_by(
        customer_id=customer.id
    ).all()

    for item in values:
        custom_values[str(item.field_id)] = item.value

    data = {
        "name": customer.name,
        "address": customer.address,
        "number": customer.number,
        "price": str(customer.price),
        "custom_fields": custom_values
    }

    # ادامه منطق قبلی ساخت نسخه و Hash بدون تغییر

    last_version = (
        CustomerVersion.query
        .filter_by(customer_id=customer.id)
        .order_by(CustomerVersion.version_number.desc())
        .first()
    )

    if last_version is None:

        version_number = 1
        previous_version_id = None
        previous_hash = None

    else:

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

# =========================================
# Add Customer
# =========================================

@app.route("/customer/add", methods=["GET", "POST"])
def add_customer():

    admin_id = session.get("business_admin_id")

    if not admin_id:
        flash("ابتدا وارد حساب Admin شوید.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    admin = BusinessAdmin.query.get_or_404(admin_id)

    fields = CustomerField.query.filter_by(
        business_admin_id=admin.id,
        is_active=True
    ).order_by(
        CustomerField.position.asc(),
        CustomerField.id.asc()
    ).all()

    if request.method == "GET":
        return render_template(
            "Businessadmin/add_customer.html",
            admin=admin,
            fields=fields
        )

    name = request.form.get("name", "").strip()
    address = request.form.get("address", "").strip()
    number = request.form.get("number", "").strip()
    price = request.form.get("price", "0").strip()

    if not name or not address or not number:
        flash("نام، آدرس و شماره ضروری است.", "error")
        return redirect(url_for("Business_Manager.add_customer"))

    try:
        price = Decimal(price)
        if not price.is_finite() or price < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        flash("قیمت واردشده معتبر نیست.", "error")
        return redirect(url_for("Business_Manager.add_customer"))

    try:

        # ایجاد Customer
        customer = Customer(
            business_admin_id=admin.id,
            name=name,
            address=address,
            number=number,
            price=price
        )

        db.session.add(customer)
        db.session.flush()

        # ذخیره فیلدهای سفارشی
        for field in fields:

            key = f"custom_{field.id}"

            if field.field_type == "checkbox":
                value_list = request.form.getlist(key)

                if field.required and not value_list:
                    raise ValueError(
                        f"فیلد {field.name} ضروری است."
                    )

                if field.options:
                    if any(v not in field.options for v in value_list):
                        raise ValueError(
                            f"مقدار فیلد {field.name} معتبر نیست."
                        )

                value = json.dumps(
                    value_list,
                    ensure_ascii=False
                )

            else:
                value = request.form.get(key, "").strip()

                if field.required and not value:
                    raise ValueError(
                        f"فیلد {field.name} ضروری است."
                    )

                if field.field_type in ["select", "radio"]:
                    if value and value not in (field.options or []):
                        raise ValueError(
                            f"مقدار فیلد {field.name} معتبر نیست."
                        )

            db.session.add(
                CustomerFieldValue(
                    customer_id=customer.id,
                    field_id=field.id,
                    value=value
                )
            )

        # ثبت اولین نسخه Customer همراه با Custom Fields
        create_customer_version(
            customer,
            admin.id
        )

        db.session.commit()

        flash("مشتری موفقانه ثبت شد.", "success")

        return redirect(
            url_for(
                "Business_Manager.Business_admin_page",
                id=admin.id
            )
        )

    except ValueError as e:

        db.session.rollback()
        flash(str(e), "error")

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Customer creation failed")
        flash("هنگام ثبت مشتری خطایی رخ داد.", "error")

    return redirect(url_for("Business_Manager.add_customer"))
# =========================================
# Edit Customer
# =========================================

@app.route(
    "/customer/<int:customer_id>/edit",
    methods=["GET", "POST"]
)
def edit_customer(customer_id):

    admin = get_current_admin()

    if admin is None:
        flash("ابتدا وارد حساب Admin شوید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    # بررسی مالکیت مشتری
    customer = Customer.query.filter_by(
        id=customer_id,
        business_admin_id=admin.id
    ).first_or_404()

    # فقط فیلدهای فعال قابل ویرایش هستند
    fields = CustomerField.query.filter_by(
        business_admin_id=admin.id,
        is_active=True
    ).order_by(
        CustomerField.position.asc(),
        CustomerField.id.asc()
    ).all()

    # دریافت مقادیر فعلی فیلدهای سفارشی
    values = CustomerFieldValue.query.filter_by(
        customer_id=customer.id
    ).all()

    custom_values = {
        item.field_id: item.value
        for item in values
    }

    # نمایش صفحه ویرایش
    if request.method == "GET":

        return render_template(
            "Businessadmin/edit_customer.html",
            admin=admin,
            customer=customer,
            fields=fields,
            custom_values=custom_values
        )

    # دریافت اطلاعات اصلی
    name = request.form.get("name", "").strip()
    address = request.form.get("address", "").strip()
    number = request.form.get("number", "").strip()
    raw_price = request.form.get("price", "0").strip()

    if not name or not address or not number:
        flash("نام، آدرس و شماره ضروری است.", "error")
        return redirect(
            url_for(
                "Business_Manager.edit_customer",
                customer_id=customer.id
            )
        )

    # بررسی قیمت
    try:
        price = Decimal(raw_price)

        if not price.is_finite() or price < 0:
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        flash("قیمت واردشده معتبر نیست.", "error")
        return redirect(
            url_for(
                "Business_Manager.edit_customer",
                customer_id=customer.id
            )
        )

    try:

        # به‌روزرسانی اطلاعات اصلی
        customer.name = name
        customer.address = address
        customer.number = number
        customer.price = price

        # به‌روزرسانی فیلدهای سفارشی فعال
        for field in fields:

            key = f"custom_{field.id}"

            if field.field_type == "checkbox":

                value_list = request.form.getlist(key)

                if field.required and not value_list:
                    raise ValueError(
                        f"فیلد {field.name} ضروری است."
                    )

                if field.options:
                    if any(v not in field.options for v in value_list):
                        raise ValueError(
                            f"مقدار فیلد {field.name} معتبر نیست."
                        )

                value = json.dumps(
                    value_list,
                    ensure_ascii=False
                )

            else:

                value = request.form.get(key, "").strip()

                if field.required and not value:
                    raise ValueError(
                        f"فیلد {field.name} ضروری است."
                    )

                if field.field_type in ["select", "radio"]:
                    if value and value not in (field.options or []):
                        raise ValueError(
                            f"مقدار فیلد {field.name} معتبر نیست."
                        )

            # پیدا کردن مقدار قبلی
            item = CustomerFieldValue.query.filter_by(
                customer_id=customer.id,
                field_id=field.id
            ).first()

            if item:
                item.value = value

            else:
                db.session.add(
                    CustomerFieldValue(
                        customer_id=customer.id,
                        field_id=field.id,
                        value=value
                    )
                )

        # ثبت نسخه جدید همراه با Hash
        create_customer_version(
            customer,
            admin.id
        )

        db.session.commit()

        flash("اطلاعات مشتری موفقانه ویرایش شد.", "success")

        return redirect(
            url_for(
                "Business_Manager.customer_details",
                customer_id=customer.id
            )
        )

    except ValueError as e:

        db.session.rollback()
        flash(str(e), "error")

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Customer editing failed"
        )

        flash("هنگام ویرایش مشتری خطایی رخ داد.", "error")

    return redirect(
        url_for(
            "Business_Manager.edit_customer",
            customer_id=customer.id
        )
    )
# =========================================
# Rollback Customer
# =========================================

def rollback_customer(customer, version_number, admin_id):

    target_version = (
        CustomerVersion.query
        .filter_by(
            customer_id=customer.id,
            version_number=version_number
        )
        .first()
    )

    if target_version is None:
        raise ValueError("Version پیدا نشد")

    data = target_version.data

    customer.name = data["name"]
    customer.address = data["address"]
    customer.number = data["number"]
    customer.price = Decimal(data.get("price", "0"))

    custom_values = data.get("custom_fields", {})

    for field_id, value in custom_values.items():

        item = CustomerFieldValue.query.filter_by(
            customer_id=customer.id,
            field_id=int(field_id)
        ).first()

        if item:
            item.value = value

        else:
            db.session.add(
                CustomerFieldValue(
                    customer_id=customer.id,
                    field_id=int(field_id),
                    value=value
                )
            )

    new_version = create_customer_version(
        customer,
        admin_id
    )

    return new_version

# =========================================
# Customer Fields Manager
# =========================================

CUSTOMER_FIELD_TYPES = [
    "text",
    "number",
    "email",
    "date",
    "textarea",
    "select",
    "checkbox",
    "radio"
]


def get_current_admin():

    admin_id = session.get("business_admin_id")

    if not admin_id:
        return None

    return BusinessAdmin.query.get(admin_id)


def get_field_options(field_type):

    if field_type not in ["select", "checkbox", "radio"]:
        return None

    raw_options = request.form.get("options", "")

    options = [
        option.strip()
        for option in raw_options.splitlines()
        if option.strip()
    ]

    if not options:
        raise ValueError("برای این نوع فیلد باید گزینه وارد کنید.")

    # جلوگیری از گزینه‌های تکراری
    options = list(dict.fromkeys(options))

    return options


def get_field_form_data():

    name = request.form.get("name", "").strip()

    field_type = request.form.get("field_type", "").strip()

    placeholder = request.form.get("placeholder", "").strip()

    required = request.form.get("required") == "on"

    if not name:
        raise ValueError("نام فیلد ضروری است.")

    if field_type not in CUSTOMER_FIELD_TYPES:
        raise ValueError("نوع فیلد معتبر نیست.")

    options = get_field_options(field_type)

    return {
        "name": name,
        "field_type": field_type,
        "placeholder": placeholder,
        "required": required,
        "options": options
    }


# =========================================
# Customer Fields Page
# =========================================

@app.route(
    "/Business_Manager/admin/<int:admin_id>/customer-fields",
    methods=["GET"]
)
def customer_fields_page(admin_id):

    admin = get_current_admin()

    if admin is None or admin.id != admin_id:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    fields = CustomerField.query.filter_by(
        business_admin_id=admin.id
    ).order_by(
        CustomerField.position.asc(),
        CustomerField.id.asc()
    ).all()

    return render_template(
        "Businessadmin/customer_fields.html",
        admin=admin,
        fields=fields,
        field_types=CUSTOMER_FIELD_TYPES
    )


# =========================================
# Add Customer Field
# =========================================

@app.route(
    "/Business_Manager/admin/customer-fields/add",
    methods=["POST"]
)
def add_customer_field():

    admin = get_current_admin()

    if admin is None:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    try:

        data = get_field_form_data()

        field = CustomerField(
            business_admin_id=admin.id,
            name=data["name"],
            field_type=data["field_type"],
            placeholder=data["placeholder"],
            required=data["required"],
            options=data["options"]
        )

        db.session.add(field)
        db.session.commit()

        flash("فیلد جدید موفقانه اضافه شد.", "success")

    except ValueError as e:

        db.session.rollback()
        flash(str(e), "error")

    except Exception:

        db.session.rollback()
        current_app.logger.exception("Add customer field failed")
        flash("در اضافه‌کردن فیلد خطا رخ داد.", "error")

    return redirect(
        url_for(
            "Business_Manager.customer_fields_page",
            admin_id=admin.id
        )
    )


# =========================================
# Edit Customer Field
# =========================================

@app.route(
    "/Business_Manager/admin/customer-fields/<int:field_id>/edit",
    methods=["POST"]
)
def edit_customer_field(field_id):

    admin = get_current_admin()

    if admin is None:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    field = CustomerField.query.filter_by(
        id=field_id,
        business_admin_id=admin.id
    ).first()

    if field is None:
        flash("فیلد پیدا نشد یا متعلق به شما نیست.", "error")
        return redirect(
            url_for(
                "Business_Manager.customer_fields_page",
                admin_id=admin.id
            )
        )

    try:

        data = get_field_form_data()

        field.name = data["name"]
        field.field_type = data["field_type"]
        field.placeholder = data["placeholder"]
        field.required = data["required"]
        field.options = data["options"]

        db.session.commit()

        flash("فیلد موفقانه ویرایش شد.", "success")

    except ValueError as e:

        db.session.rollback()
        flash(str(e), "error")

    except Exception:

        db.session.rollback()
        current_app.logger.exception("Edit customer field failed")
        flash("در ویرایش فیلد خطا رخ داد.", "error")

    return redirect(
        url_for(
            "Business_Manager.customer_fields_page",
            admin_id=admin.id
        )
    )


# =========================================
# Deactivate Customer Field
# =========================================

@app.route(
    "/Business_Manager/admin/customer-fields/<int:field_id>/deactivate",
    methods=["POST"]
)
def deactivate_customer_field(field_id):

    admin = get_current_admin()

    if admin is None:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    field = CustomerField.query.filter_by(
        id=field_id,
        business_admin_id=admin.id
    ).first()

    if field is None:
        flash("فیلد پیدا نشد.", "error")

    else:

        # حذف واقعی انجام نمی‌شود
        field.is_active = False

        db.session.commit()

        flash(
            "فیلد غیرفعال شد. اطلاعات قبلی آن حفظ شده است.",
            "success"
        )

    return redirect(
        url_for(
            "Business_Manager.customer_fields_page",
            admin_id=admin.id
        )
    )


# =========================================
# Restore Customer Field
# =========================================

@app.route(
    "/Business_Manager/admin/customer-fields/<int:field_id>/restore",
    methods=["POST"]
)
def restore_customer_field(field_id):

    admin = get_current_admin()

    if admin is None:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(
            url_for("Business_Manager.Business_admin_login")
        )

    field = CustomerField.query.filter_by(
        id=field_id,
        business_admin_id=admin.id
    ).first()

    if field is None:
        flash("فیلد پیدا نشد.", "error")

    else:

        field.is_active = True

        db.session.commit()

        flash("فیلد دوباره فعال شد.", "success")

    return redirect(
        url_for(
            "Business_Manager.customer_fields_page",
            admin_id=admin.id
        )
    )
@app.route("/Business_Manager/admin/<int:admin_id>/customers")
def customers_page(admin_id):
    admin = get_current_admin()

    if admin is None or admin.id != admin_id:
        flash("اجازه دسترسی ندارید.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    q = request.args.get("q", "").strip()

    query = Customer.query.filter_by(
        business_admin_id=admin.id
    )

    if q:
        query = query.filter(
            db.or_(
                Customer.name.ilike(f"%{q}%"),
                Customer.number.ilike(f"%{q}%")
            )
        )

    customers = query.order_by(Customer.id.desc()).all()

    return render_template(
        "Businessadmin/customers.html",
        admin=admin,
        customers=customers,
        q=q
    )
@app.route("/Business_Manager/customer/<int:customer_id>")
def customer_details(customer_id):

    admin = get_current_admin()

    if admin is None:
        flash("ابتدا وارد حساب Admin شوید.", "error")
        return redirect(url_for("Business_Manager.Business_admin_login"))

    customer = Customer.query.filter_by(
        id=customer_id,
        business_admin_id=admin.id
    ).first_or_404()

    # تمام فیلدهای مشتری، حتی فیلدهای غیرفعال
    fields = CustomerField.query.filter_by(
        business_admin_id=admin.id
    ).order_by(CustomerField.position.asc()).all()

    # مقادیر فیلدهای سفارشی
    values = CustomerFieldValue.query.filter_by(
        customer_id=customer.id
    ).all()

    custom_values = {
        item.field_id: item.value
        for item in values
    }

    # تاریخچه نسخه‌ها
    versions = CustomerVersion.query.filter_by(
        customer_id=customer.id
    ).order_by(
        CustomerVersion.version_number.desc()
    ).all()

    return render_template(
        "Businessadmin/customer_details.html",
        admin=admin,
        customer=customer,
        fields=fields,
        custom_values=custom_values,
        versions=versions
    )