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
from extention import mail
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
                url_for("Business_Manager.Business_Manager_page")
            )

        else:
            flash("کد اشتباه است.", "error")


    return render_template(
        "Business_Manager/verify.html"
    )

@app.route("/Business_Manager/page", methods=["GET", "POST"])
def Business_Manager_page():
    return "sssss"

