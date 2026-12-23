import config
import datetime
import sys
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from sqlalchemy.pool import NullPool

app = Flask(__name__, static_folder="static/")
app.secret_key = os.urandom(24)
app.config["SQLALCHEMY_DATABASE_URI"] = config.SQLALCHEMY_DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = config.SQLALCHEMY_TRACK_MODIFICATIONS
# /start_over replaces the database file, so no connection may outlive its request.
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"poolclass": NullPool}
app.config["UPLOAD_FOLDER"] = config.WEB_UPLOADDIR
app.config['SECRET_KEY'] = 'dvga'
app.config["JWT_SECRET_KEY"] = 'dvga'
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = datetime.timedelta(minutes=120)
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = datetime.timedelta(days=30)
app.config["JWT_IDENTITY_CLAIM"] = "identity"
app.config["JWT_COOKIE_CSRF_PROTECT"] = False

auth = JWTManager(app)

app.app_protocol = lambda environ_path_info: 'graphql-ws'

db = SQLAlchemy(app)

if __name__ == '__main__':
  sys.setrecursionlimit(100000)

  os.popen("python3 setup.py").read()

  from core.views import *
  from gevent import pywsgi
  from geventwebsocket.handler import WebSocketHandler
  from version import VERSION

  server = pywsgi.WSGIServer((config.WEB_HOST, int(config.WEB_PORT)), app, handler_class=WebSocketHandler)
  print("DVGA Server Version: {version} Running...".format(version=VERSION))
  server.serve_forever()