# extensions.py
# All Flask extensions are initialized here WITHOUT the app object.
# This breaks the circular import between app.py and models.py.

from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager

db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()