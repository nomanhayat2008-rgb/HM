import os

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

    # صفحات عمومی
    public_routes = [
        "Business_Manager.Business_Manager_login",
        "Business_Manager.verify",
        "Business_Manager.Business_admin_login",
        "static"
    ]

    if request.endpoint in public_routes:
        return

    # صفحات Admin
    admin_routes = [
        "Business_Manager.Business_admin_page",
        "Business_Manager.edit_customer"
    ]

    if request.endpoint in admin_routes:

        if not (session.get("business_admin_id") or session.get("Business_Manager_login")):
            
            flash("ابتدا وارد حساب شوید.", "error")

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

    # حالت اول: ورود از طریق حساب Admin
    if admin_id:

        admin = BusinessAdmin.query.get_or_404(id)

        return render_template(
            "Businessadmin/page.html",
            admin=admin
        )

    # حالت دوم: ورود از طریق حساب Business Manager
    elif manager_id:

        manager = Business_Manager.query.get_or_404(manager_id)

        admin = BusinessAdmin.query.get_or_404(id)

        if admin:
            return render_template(
                "Businessadmin/page.html",
                admin=admin
            )

        flash("ادمین مربوط به حساب شما پیدا نشد!", "error")

    else:
        flash("ابتدا وارد حساب شوید.", "error")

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
        "price": customer.price,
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
# Edit Customer
# =========================================

@app.route(
    "/customer/<int:customer_id>/edit",
    methods=["POST"]
)
def edit_customer(customer_id):

    customer = Customer.query.get_or_404(customer_id)

    admin_id = session.get("business_admin_id")

    admin = BusinessAdmin.query.get_or_404(admin_id)

    # بررسی مالکیت مشتری
    # این شرط به ساختار رابطه Customer و Admin وابسته است.
    # باید FK مربوط به admin را مطابق مدل Customer تنظیم کنی.

    name = request.form.get("name", "").strip()
    address = request.form.get("address", "").strip()
    number = request.form.get("number", "").strip()

    if not name or not address or not number:

        flash("تمام فیلدها ضروری است.", "error")

        return redirect(request.referrer or url_for(
            "Business_Manager.Business_admin_page"
        ))

    customer.name = name
    customer.address = address
    customer.number = number

    create_customer_version(
        customer,
        admin.id
    )

    db.session.commit()

    return redirect(
        url_for("customer.show", customer_id=customer.id)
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
    customer.price = data["price"]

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