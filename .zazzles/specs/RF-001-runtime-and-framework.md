# RF-001: Supported Python, web framework and data layer

Status: Proposed. Owner: the team of this repository.

## Problem and scope

Findings from the Audit of commit 737672e8 (2026-12-23) that need more than a new version number:

| Finding | Advisories | What blocks the upgrade |
|---|---|---|
| Python 3.10 (Dockerfile, CI) | end of life since 2026-10 | Werkzeug 2.2.2 and gevent 22.10.2 do not run on Python 3.14 or later |
| Werkzeug 2.2.2, Flask 2.2.2 | 10 and 2 | Flask-GraphQL-Auth 1.3.3 imports `_app_ctx_stack`, which Flask 2.3 removed |
| PyJWT 2.0.1 | 14 | Flask-GraphQL-Auth 1.3.3 requires `PyJWT==2.0.1` and has no newer release (last one: 2021) |
| SQLAlchemy 1.4.44 | 1 | graphene-sqlalchemy 2.3.0 requires `SQLAlchemy<2` (last stable release: 2020) |
| gevent 22.10.2 | 1 | none, but it has to move with Python |

Affected callers: `app.py` (extensions and settings), `core/views.py` (login, object types), the
Dockerfile and the hosted checks.

What stays the same for clients: every GraphQL type, field, argument and default, all status codes,
the error texts except for those named below, the pages, the subscriptions, the token claims `type`, `iat`, `nbf`, `jti`,
`identity` and `exp`, both token lifetimes, and tokens that were issued before.

Out of scope: weaknesses in the application's own code. An upgrade does not remove them.

## Design

### 1. Tokens: Flask-JWT-Extended in place of Flask-GraphQL-Auth

The application uses three things: the extension object and the functions `create_access_token` and
`create_refresh_token`. Flask-JWT-Extended 4.7.4 has functions with the same names. It is maintained,
has the MIT licence, no published advisory, and uses the current PyJWT.

Settings in `app.py` keep the tokens as they are:

| Setting | Value | Why |
|---|---|---|
| `JWT_ACCESS_TOKEN_EXPIRES` | `timedelta(minutes=120)` | the old package read 120 as minutes, the new one would read seconds |
| `JWT_REFRESH_TOKEN_EXPIRES` | `timedelta(days=30)` | the old package read 30 as days |
| `JWT_IDENTITY_CLAIM` | `identity` | the application reads this claim. The new default is `sub` |
| `JWT_COOKIE_CSRF_PROTECT` | `False` | the application sends no token in a cookie. Without this, each token gets a `csrf` claim that nothing uses |

One visible difference: tokens get the additional claim `fresh: false`. Nothing reads it.

Considered: a few own lines around `jwt.encode`. Refused, because the project's rules allow no own
code for sign-in.

### 2. Python 3.15 with Flask 3.1 and Werkzeug 3.1

- Python 3.15 is the newest supported line, with security fixes until 2031-10. Audit names 3.12 as
  the fallback (until 2028-10). It is not needed: all packages run on 3.15.
- Flask 3.1.3 and Werkzeug 3.1.9 move in the same unit. No version of the old line runs on 3.15.
- gevent 26.9.0, greenlet 3.5.6, zope.event 6.2 and zope.interface 8.7 have builds for 3.15.
- exceptiongroup and tomli leave: pytest needs them only below Python 3.11.
- One visible difference: a resolver that is reached without a JSON body, by GET or by a form, is
  still refused with status 200 and `null` data, but the message of the framework changes from
  `400 Bad Request: The browser (or proxy) sent ...` to
  `415 Unsupported Media Type: Did not attempt to load JSON data ...`. The test follows.
- The Dockerfile, the hosted checks and the README name the same version.

### 3. Data layer: an own module in place of graphene-sqlalchemy

`core/sqlalchemy_types.py`, about 100 lines, builds GraphQL object types from the models. It covers
what the four types of this application use:

- string, date and time, integer and boolean columns, and primary keys as `ID`
- required fields for columns that cannot be null
- relationships to one and to many
- `exclude_fields`, own resolvers and `get_query`

A column type that it does not know is an error at start-up.

Then SQLAlchemy 2.1.10 and Flask-SQLAlchemy 3.1.1. SQLAlchemy 2.0.59 also fixes the finding, but
2.1 is the newer line, and it needed no additional change in the trial.

SQLAlchemy 2 keeps SQLite connections in a pool, and 1.4 did not. `/start_over` replaces the
database file, so a kept connection reads or writes a file that no longer exists. The setting
`SQLALCHEMY_ENGINE_OPTIONS = {"poolclass": NullPool}` restores a connection for each request.

Considered:

| Option | Why not |
|---|---|
| graphene 3 with graphene-sqlalchemy 3.0 | only a pre-release. Flask-GraphQL and graphql-ws 0.4 have no version for graphene 3, so the whole GraphQL layer, its middleware and its error texts would change |
| Forcing SQLAlchemy 2 below graphene-sqlalchemy 2.3 | pip refuses the conflict, and the package has never supported it |

What this leaves: graphene 2, graphql-core 2, Flask-GraphQL, graphql-ws, promise, Rx 1 and
gevent-websocket get no more fixes. None has a known advisory today. A move to graphene 3 is a
project of its own.

## Project conventions

Two spaces of indentation in `core/`, settings in `app.py`, exact versions in `requirements.txt`,
tests over HTTP against the running application.

## Delivery

`requirements.txt` is one shared file, so the units are one chain. The planned exception is
`depth`: small layers are easier to review than fewer large ones.

| Unit | Branch | Parent | Review area | Estimated files | Behaviour change |
|---|---|---|---|---|---|
| 1 | `zazzles/replace-graphql-auth` | this specification | sign-in tokens | 5 | the claim `fresh` |
| 2 | `zazzles/python-3.15` | unit 1 | runtime and framework | 5 | the message for a request without JSON |
| 3 | `zazzles/sqlalchemy-2` | unit 2 | data layer | 5 | the link inside database error texts |

Unit 1 comes before the runtime because the old package blocks Flask 2.3 and later, and it runs on
Python 3.10 too. Each unit can be reverted alone, from the top of the chain down. No unit changes
the database schema or stored data.

## Evidence and acceptance

For each unit, on its own commit:

1. A clean install gives exactly the versions in `requirements.txt`, and `pip check` passes.
2. `python3 -m pytest tests/*` passes, also in the hosted checks. `test_schema.py` compares the whole
   schema, `test_tokens.py` the claims and lifetimes, `test_subscriptions.py` a live subscription,
   and `test_requests.py` normal, malformed and refused requests and `/start_over`.
3. The same 122 requests to the old and to the new application give the same answers, except for the
   differences named above.
4. The image builds, starts and reports the new Python version.
5. Audit no longer lists the findings of the unit, in the full and in the production scope, and the
   new versions are outside the affected ranges of the first audit.

Negative controls: without the timedelta values the lifetime test fails; without the pool setting
the test of `/start_over` fails; without `exclude_fields` the schema test fails.

Open after this work: the token key is short and `me` reads tokens without checking the signature.
Both are in the application's own code and need the team.
