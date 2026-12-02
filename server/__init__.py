import os

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_admin import Admin
from flask_admin.theme import Bootstrap4Theme
from flask_babel import Babel
from flask_bootstrap import Bootstrap4
from flask_compress import Compress
from flask_login import login_user, logout_user
from flask_wtf import FlaskForm
from safe_redirect_url import url_has_allowed_host_and_scheme
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, SubmitField
from wtforms.validators import DataRequired

from server.admin import SchedulesView, SecureAdminIndexView
from server.api.routes import api_bp

from .extensions import cache, csrf, login_manager


class LoginForm(FlaskForm):
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign In")


class SimpleAdminUser:
    authenticated: bool = True

    def __init__(self) -> None:
        super().__init__()

    @property
    def is_active(self):
        return True

    @property
    def is_authenticated(self):
        return self.authenticated

    @property
    def is_anonymous(self):
        return not self.authenticated

    def get_id(self):
        return "admin"


def create_app(serve_frontend: bool = True) -> Flask:
    app = Flask(__name__)

    app.config.from_mapping(
        BABEL_DEFAULT_LOCALE="es",
        CACHE_TYPE="SimpleCache",
        CACHE_DEFAULT_TIMEOUT=10,
        BOOTSTRAP_BOOTSWATCH_THEME="cerulean",
        # TODO: remove these!!!
        BABEL_DEFAULT_TIMEZONE="UTC-3",
        SCHEDULE_SPREADSHEET_ID="1R8h8MMmScmaM_TStfjbgKG62WkQp8aTOzZX2GDEH92w",
        SCHEDULE_WORKSHEET_NAME="Reservas",
        SECRET_KEY="0198356b3e172a6d5ef929754abd246bd0793095b01f2194",
        ADMIN_PASSWORD="123test",
    )
    app.config.from_prefixed_env(prefix="APP")

    cache.init_app(app)

    login_manager.init_app(app)

    csrf.init_app(app)

    app.register_blueprint(api_bp)

    bootstrap = Bootstrap4()
    bootstrap.init_app(app)

    babel = Babel()
    babel.init_app(app)

    admin = Admin(
        app,
        name="Turnero Ultima",
        theme=Bootstrap4Theme(swatch="cerulean"),
        index_view=SecureAdminIndexView(),
    )
    admin.add_view(SchedulesView())

    compress = Compress()
    compress.init_app(app)

    admin_password_hash = generate_password_hash(app.config["ADMIN_PASSWORD"])

    @login_manager.user_loader
    def load_user(user_id):
        if user_id != "admin":
            return None
        return SimpleAdminUser()

    FRONTEND_PATH = os.path.abspath("frontend/build")

    if serve_frontend:

        @app.route("/")
        def index():
            return rootStatic("index.html")

        @app.route("/<path:path>")
        def rootStatic(path: str | None = None):
            if not path:
                return send_from_directory(FRONTEND_PATH, "index.html")
            return send_from_directory(FRONTEND_PATH, path)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        form = LoginForm()
        if form.validate_on_submit():
            assert form.password.data
            password_matches = check_password_hash(
                admin_password_hash, form.password.data
            )
            if not password_matches:
                abort(401)
            login_user(SimpleAdminUser())

            flash("Logged in successfully.")

            next = request.args.get("next") or url_for("index")
            # url_has_allowed_host_and_scheme should check if the url is safe
            # for redirects, meaning it matches the request host.
            if not url_has_allowed_host_and_scheme(next, request.host):
                return abort(400)

            return redirect(next)
        else:
            print(form.errors)
        return render_template("login.html", form=form)

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        logout_user()
        return redirect(url_for("index"))

    return app
