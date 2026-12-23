import base64
import hashlib
import hmac
import json
import time

import pytest

from common import GRAPHQL_URL, graph_query

def login():
    query = 'mutation { login(username: "operator", password: "password123") { accessToken refreshToken } }'
    return graph_query(GRAPHQL_URL, query).json()['data']['login']

def segment(token, index):
    part = token.split('.')[index]
    return json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))

def craft(payload, **header):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip('=')
    return '.'.join([encode({'alg': 'HS256', 'typ': 'JWT', **header}), encode(payload), 'c2ln'])

def me(token):
    query = 'query { me(token: "%s") { id username password } }' % token
    return graph_query(GRAPHQL_URL, query).json()

@pytest.mark.parametrize('field, kind, lifetime', [
    ('accessToken', 'access', 120 * 60),
    ('refreshToken', 'refresh', 30 * 24 * 60 * 60),
])
def test_token_claims(field, kind, lifetime):
    token = login()[field]
    claims = segment(token, 1)

    assert segment(token, 0) == {'alg': 'HS256', 'typ': 'JWT'}
    assert claims['type'] == kind
    assert claims['identity'] == 'operator'
    assert claims['exp'] - claims['iat'] == lifetime
    assert claims['nbf'] == claims['iat']
    assert abs(claims['iat'] - time.time()) < 60
    assert claims['jti']

@pytest.mark.parametrize('field', ['accessToken', 'refreshToken'])
def test_token_signature(field):
    content, signature = login()[field].rsplit('.', 1)
    expected = hmac.new(b'dvga', content.encode(), hashlib.sha256).digest()

    assert signature == base64.urlsafe_b64encode(expected).decode().rstrip('=')

def test_tokens_are_unique():
    assert segment(login()['accessToken'], 1)['jti'] != segment(login()['accessToken'], 1)['jti']

@pytest.mark.parametrize('field', ['accessToken', 'refreshToken'])
def test_me_with_a_new_token(field):
    assert me(login()[field])['data']['me'] == {'id': '2', 'username': 'operator', 'password': '******'}

@pytest.mark.parametrize('token', ['', 'x'])
def test_me_refuses_a_malformed_token(token):
    body = me(token)

    assert body['data']['me'] is None
    assert body['errors'][0]['message'] == 'Not enough segments'

def test_me_survives_a_deeply_nested_token():
    depth = 60000
    payload = '{"identity": %s%s}' % ('[' * depth, ']' * depth)
    header, _, signature = craft({}).split('.')
    token = '.'.join([header, base64.urlsafe_b64encode(payload.encode()).decode().rstrip('='), signature])

    body = me(token)

    assert body['data']['me'] is None
    assert body['errors']
    assert me(login()['accessToken'])['data']['me']['username'] == 'operator'

@pytest.mark.parametrize('header, message', [
    ({'crit': ['x']}, 'Unsupported critical extension: x'),
    ({'kid': 5}, 'Key ID header parameter must be a string'),
])
def test_me_refuses_a_malformed_token_header(header, message):
    body = me(craft({'identity': 'operator'}, **header))

    assert body['data']['me'] is None
    assert body['errors'][0]['message'] == message

def test_me_without_a_token():
    body = graph_query(GRAPHQL_URL, 'query { me { id } }').json()

    assert body['data']['me'] is None
    assert "missing 1 required positional argument: 'token'" in body['errors'][0]['message']

def test_me_without_an_identity():
    assert me(craft({}))['data']['me'] is None

def test_me_with_a_number_as_subject():
    assert me(craft({'identity': 'operator', 'sub': 5}))['data']['me']['username'] == 'operator'

@pytest.mark.parametrize('arguments', [
    'username: "", password: ""',
    'username: "operator", password: ""',
    'username: "nobody", password: "password123"',
])
def test_login_refuses_wrong_credentials(arguments):
    body = graph_query(GRAPHQL_URL, 'mutation { login(%s) { accessToken refreshToken } }' % arguments).json()

    assert body['data']['login'] is None
    assert body['errors'][0]['message'] == 'Authentication Failure'
