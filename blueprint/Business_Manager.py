from flask import (
    Blueprint,
    session,
    request,
    redirect,
    render_template,
    url_for,
    flash
)
import random

from extention import db
from model.Business_Manager import Business_Manager

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from email_validator import (
    validate_email,
    EmailNotValidError
)
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer
from flask import current_app
from extention import mail, db
from model.Customer import Customer

from model.CustomerVersion import CustomerVersion
from utils.versioning import create_hash


app = Blueprint("Business_Manager", __name__)
def get_serializer():
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"]
    )
@app.before_request
def before_request():

    if request.endpoint is None:
        return

    allow = [
        "Business_Manager.Business_Manager_login","Business_Manager.verify",
        "static"
    ]

    if session.get("Business_Manager_login") is None:

        if request.endpoint not in allow:

            flash(
                "ابتدا وارد حساب خود شوید.",
                "error"
            )

            return redirect(
                url_for(
                    "Business_Manager.Business_Manager_login"
                )
            )

@app.route("/Business_Manager/login", methods=["GET", "POST"])
def Business_Manager_login():

    if request.method == "GET":
        return render_template("Business_Manager/login.html")

    login = request.form.get("login")

    name = request.form.get("Business_Manager_name", "").strip()
    email = request.form.get("Business_Manager_email", "").strip().lower()
    password = request.form.get("password", "").strip()

    

    # اعتبارسنجی ایمیل
    try:
        email = validate_email(email).email
    except EmailNotValidError:
        flash("ایمیل معتبر نیست.", "error")
        return redirect(url_for("Business_Manager.Business_Manager_login"))

    # =========================
    # ورود
    # =========================
    if login == "1":

        bm = Business_Manager.query.filter_by(
            Business_Manager_email=email
        ).first()

        if bm is None:
            flash("حساب پیدا نشد.", "error")
            return redirect(url_for("Business_Manager.Business_Manager_login"))

        if not check_password_hash(
            bm.Business_Manager_password,
            password
        ):
            flash("رمز عبور اشتباه است.", "error")
            return redirect(url_for("Business_Manager.Business_Manager_login"))

        if not bm.is_verified:
            flash("ابتدا ایمیل خود را تایید کنید.", "error")
            return redirect(
            url_for("Business_Manager.verify")
        )

        session["Business_Manager_login"] = bm.id

        flash("ورود موفق.", "success")

        return redirect(
            url_for("Business_Manager.Business_Manager_page")
        )

    # =========================
    # ثبت نام
    # =========================

    user = Business_Manager.query.filter(
        (Business_Manager.Business_Manager_email == email) |
        (Business_Manager.Business_Manager_name == name)
        ).first()
    
    if user:
            flash("ایمیل یا نام کاربری قبلاً ثبت شده است.", "error")
            return redirect(url_for("Business_Manager.Business_Manager_login"))


    hash_password = generate_password_hash(password)

    code = str(random.randint(100000, 999999))

    bm = Business_Manager(
        Business_Manager_name=name,
        Business_Manager_email=email,
        Business_Manager_password=hash_password,
        verification_code=code,
        is_verified=False
    )

    db.session.add(bm)
    db.session.commit()

    send_verify_email(email, code)
    session["verify_email"] = email
    return redirect(url_for("Business_Manager.verify"))
def send_verify_email(email, code):

    msg = Message(
        "Verification Code",
        sender=current_app.config["MAIL_USERNAME"],
        recipients=[email]
    )

    msg.body = f"""
سلام

کد تأیید شما:

{code}

این کد را در صفحه Verification وارد کنید.
"""

    mail.send(msg)
@app.route("/Business_Manager/verify", methods=["GET", "POST"])
def verify():

    email = session.get("verify_email")

    if email is None:
        flash("ابتدا ثبت نام کنید.", "error")
        return redirect(
            url_for("Business_Manager.Business_Manager_login")
        )

    bm = Business_Manager.query.filter_by(
        Business_Manager_email=email
    ).first()


    if request.method == "POST":

        code = request.form.get("code")

        if code == bm.verification_code:

            bm.is_verified = True
            bm.verification_code = None
            session["Business_Manager_login"] = bm.id
            db.session.commit()

            flash("حساب تایید شد.", "success")
           
            return redirect(
                url_for("Business_Manager.Business_Manager_page",id=bm.id)
            )

        else:
            flash("کد اشتباه است.", "error")


    return render_template(
        "Business_Manager/verify.html"
    )

@app.route("/Business_Manager/page", methods=["GET", "POST"])
def Business_Manager_page():
    id = session.get("Business_Manager_login")
    if id is None:
            flash("ابتدا ثبت نام کنید.", "error")
            return redirect(
                url_for("Business_Manager.Business_Manager_login")
            )
    bm = Business_Manager.query.filter_by(
           id=id
       ).first()
   
    return render_template("Business_Manager/page.html",bm=bm)


def create_customer_version(customer, admin_id):
    
    data = {
        "name": customer.name,
        "address": customer.address,
        "number": customer.number
    }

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

@app.route("/customer/<int:customer_id>/edit", methods=["POST"])
def edit_customer(customer_id):

    customer = Customer.query.get_or_404(customer_id)

    customer.name = request.form.get("name")
    customer.address = request.form.get("address")
    customer.number = request.form.get("number")

    admin_id = session["business_admin_id"]

    create_customer_version(
        customer,
        admin_id
    )

    db.session.commit()

    return redirect(
        url_for("customer.show", customer_id=customer.id)
    )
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

    customer.name = target_version.data["name"]
    customer.address = target_version.data["address"]
    customer.number = target_version.data["number"]

    new_version = create_customer_version(
        customer,
        admin_id
    )

    return new_version

