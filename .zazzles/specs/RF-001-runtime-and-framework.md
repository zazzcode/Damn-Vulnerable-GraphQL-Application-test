# RF-001: Supported Python, web framework and data layer

Status: Proposed. Owner: the team of this repository.

## Problem and scope

Findings from the Audit of commit 737672e8 (2026-12-23) that need more than a new version number:

| Finding | Advisories | What blocks the upgrade |
|---|---|---|
| Python 3.10 (Dockerfile, CI) | end of life since 2026-10 | Werkzeug 2.2.2 and gevent 22.10.2 do not run on Python 3.14 or later (gevent also fails to build on 3.13) |
| Werkzeug 2.2.2, Flask 2.2.2 | 10 and 2 | with Flask-GraphQL-Auth 1.3.3 the login fails from Flask 2.3 on (`json_encoder` is gone), and the import fails from Flask 3.0 on (`_app_ctx_stack` is gone) |
| PyJWT 2.0.1 | 14 | Flask-GraphQL-Auth 1.3.3 requires `PyJWT==2.0.1` and has no newer release (last one: 2021) |
| SQLAlchemy 1.4.44 | 1 | graphene-sqlalchemy 2.3.0 requires `SQLAlchemy<2` (last stable release: 2020). The advisory, GHSA-r8f3-r58r-x62g, is on the publisher's own list only, and no 1.4 release fixes it |
| gevent 22.10.2 | 1 | none, but it has to move with Python |

Affected callers: `app.py` (extensions and settings), `core/views.py` (login, object types), the
Dockerfile and the hosted checks.

What stays the same for clients: every GraphQL type, field, argument and default, the pages, the
subscriptions, the token claims `type`, `iat`, `nbf`, `jti`, `identity` and `exp`, both token
lifetimes, and tokens that were issued before. Status codes and error texts stay the same except for
the [differences we found](#differences-for-clients).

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

PyJWT 2.15.1 writes a warning, because the application's key has only 4 characters. It also catches
the error of a deeply nested token (GHSA-42vr-xj54-vc7v), but on Python 3.10 the server still stops:
`app.py` sets the recursion limit to 100000, and Python 3.10 does not protect its own stack. That
advisory is therefore fixed by unit 2, not by unit 1.

Considered:

| Option | Why not |
|---|---|
| Flask-JWT, Flask-JWT-Simple | last releases in 2015 and 2017 |
| flask-praetorian 1.6.2 | a whole user and password system with five more packages |
| Authlib 1.10.0 | a library for OAuth. It has no functions for this, so own code for sign-in would be needed |
| a few own lines around `jwt.encode` | the project's rules allow no own code for sign-in |

### 2. Python 3.15 with Flask 3.1 and Werkzeug 3.1

- Python 3.15 is the newest supported line, with security fixes until 2031-10. Audit names 3.12 as
  the fallback (until 2028-10). It is not needed: all packages run on 3.15.
- Flask 3.1.3 and Werkzeug 3.1.9 move in the same unit. Version 2.2 does not run on 3.15, and 2.3 has
  open advisories.
- gevent 26.9.0, greenlet 3.5.6, zope.event 6.2 and zope.interface 8.7 have builds for 3.15.
- exceptiongroup and tomli leave: pytest needs them only below Python 3.11.
- Forms sent as `multipart/form-data` get the limits of Werkzeug 3: at most 1000 parts and 500 kB of
  text fields. This is accepted, because it is the fix for an overload (GHSA-xg9f-g7g7-2323), and the
  application's own pages send JSON.
- The Dockerfile, the hosted checks and the README name the same version.

### 3. Data layer: an own module in place of graphene-sqlalchemy

`core/sqlalchemy_types.py`, about 100 lines, builds GraphQL object types from the models. It covers
what the four types of this application use:

- string, date and time, integer and boolean columns, and primary keys as `ID`
- required fields for columns that cannot be null
- relationships to one and to many
- `exclude_fields`, own resolvers and `get_query`

A column type that it does not know is an error at start-up. The module works with SQLAlchemy 1.4 and
2.1, so it comes first, without a new SQLAlchemy.

### 4. SQLAlchemy 2.1

SQLAlchemy 2.1.10 with Flask-SQLAlchemy 3.1.1. SQLAlchemy 2.0.59 also fixes the finding and is the
fallback. 2.1 is the newer line, and it needed no additional change in the trial.

SQLAlchemy 2 keeps SQLite connections in a pool, and 1.4 did not. `/start_over` replaces the
database file, so a kept connection reads or writes a file that no longer exists. The setting
`SQLALCHEMY_ENGINE_OPTIONS = {"poolclass": NullPool}` restores a connection for each request.

Considered for 3 and 4:

| Option | Why not |
|---|---|
| Staying on SQLAlchemy 1.4 | the finding stays open. No 1.4 release fixes it |
| Forcing SQLAlchemy 2 below graphene-sqlalchemy 2.3 | pip refuses the conflict, and the package has never supported it |
| graphene 3 with graphene-sqlalchemy 3.0 | only a pre-release (3.0.0rc2, 2024). Flask-GraphQL and graphql-ws 0.4 have no version for graphene 3, so the whole GraphQL layer, its middleware and its error texts would change. graphql-server 3 could replace Flask-GraphQL in such a project |
| strawberry-sqlalchemy-mapper 0.9 | needs Strawberry in place of graphene: a new GraphQL layer too |

What this leaves, with no more fixes from the publishers: graphene 2, graphql-core 2, graphql-relay 2,
graphql-server-core 1.2, Flask-GraphQL, graphql-ws 0.4, promise, Rx 1, aniso8601 7, gevent-websocket
and Flask-Sockets (a commit of a fork, last changed in 2022). Flask-SQLAlchemy 3.1.1 is the current
release, but dates from 2023. None has a known advisory today. A move to graphene 3 is a project of
its own.

## Differences for clients

These are the differences we found, with 122 recorded requests, about 90 more of an independent
reviewer, and the tests:

| Unit | Input | Before | After |
|---|---|---|---|
| 1 | login | claims without `fresh` | one more claim, `fresh: false`. Nothing reads it |
| 1 | `me`, token whose header has `crit`, `b64: false` or a `kid` that is not a text | the user | `null` and an error |
| 1 | `me`, token with characters outside ASCII | `Invalid header string: ...` | `Invalid header padding` |
| 2 | a resolver reached without a JSON body, by GET or by a form | status 200, `null`, `400 Bad Request: The browser (or proxy) sent ...` | status 200, `null`, `415 Unsupported Media Type: Did not attempt to load JSON data ...` |
| 2 | `multipart/form-data` with more than 1000 parts or more than 500 kB of text | processed | status 413, HTML |
| 2 | invalid UTF-8 in a query string or a form | shown as the replacement character | shown as `%FF` |
| 2 | `me`, token whose `identity` is a list or an object | `sqlite3.InterfaceError ...` | `sqlite3.ProgrammingError ...` |
| 2 | `me`, deeply nested token | the server stops | `null` and an error |
| 4 | database errors | link to the pages of SQLAlchemy 1.4 | link to the pages of 2.1 |

The application itself makes none of these tokens and sends none of these forms.

## Project conventions

Two spaces of indentation in `core/`, settings in `app.py`, exact versions in `requirements.txt`,
tests over HTTP against the running application.

## Delivery

`requirements.txt` is one shared file, so the units are one chain. The planned exception is
`depth`: small layers are easier to review than fewer large ones.

| Unit | Branch | Parent | Review area | Estimated files | Behaviour change |
|---|---|---|---|---|---|
| 1 | `zazzles/replace-graphql-auth` | this specification | sign-in tokens | 4 | rows of unit 1 above |
| 2 | `zazzles/python-3.15` | unit 1 | runtime and framework | 6 | rows of unit 2 above |
| 3 | `zazzles/replace-graphene-sqlalchemy` | unit 2 | GraphQL types from the models | 5 | none |
| 4 | `zazzles/sqlalchemy-2` | unit 3 | data layer | 2 | row of unit 4 above |

Unit 1 comes before the runtime because the old package blocks Flask 2.3 and later, and the new one
runs on Python 3.10 too. Unit 3 also removes graphene-sqlalchemy from the README. Each unit can be
reverted alone, from the top of the chain down. No unit changes the database schema or stored data.

Rollout: build the image again, or install `requirements.txt` with Python 3.15. `setup.py` creates the
database again at every start, as before.

## Evidence and acceptance

For each unit, on its own commit:

1. A clean install gives exactly the versions in `requirements.txt`, and `pip check` passes.
2. `python3 -m pytest tests/*` passes, also in the hosted checks. `test_schema.py` compares the whole
   schema, `test_tokens.py` the claims and lifetimes, `test_subscriptions.py` a live subscription,
   and `test_requests.py` normal, malformed and refused requests and `/start_over`. Unit 1 adds tests
   for the token headers, unit 2 for the deeply nested token and the form limits, each followed by a
   normal request. Unit 3 adds tests of the module itself: an unknown column type, `exclude_fields`,
   required columns and relationships in both directions.
3. The same 122 requests to the old and to the new application give the same answers, except for the
   differences named above. This set is in the private run records. The tests are the part that anyone
   can repeat. For unit 3 the printed schema of the old package and of the module is the same.
4. The image builds, starts and reports the new Python version.
5. Audit no longer lists the findings of the unit, in the full and in the production scope, and the
   new versions are outside the affected ranges of the first audit.

Negative controls: without the timedelta values the lifetime test fails; without the pool setting
the test of `/start_over` fails; without `exclude_fields` the schema test fails.

Open after this work: the token key is short and `me` reads tokens without checking the signature.
Both are in the application's own code and need the team.
