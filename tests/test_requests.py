import datetime
import time
import uuid

import pytest
import requests

from common import URL, GRAPHQL_URL, GRAPHIQL_URL, graph_query

@pytest.fixture(autouse=True)
def easy_mode():
    requests.get(URL + '/difficulty/easy')
    yield
    requests.get(URL + '/difficulty/easy')

def data(query):
    r = graph_query(GRAPHQL_URL, query)
    assert r.status_code == 200
    assert 'errors' not in r.json()
    return r.json()['data']

def create_paste(title):
    query = 'mutation { createPaste(title: "%s", content: "Test", public: true) { paste { id } } }' % title
    return data(query)['createPaste']['paste']['id']

@pytest.mark.parametrize('path, text', [
    ('/', 'Damn Vulnerable GraphQL Application'),
    ('/about', 'About'),
    ('/create_paste', 'Create Paste'),
    ('/import_paste', 'Import Paste'),
    ('/upload_paste', 'Upload Paste'),
    ('/my_pastes', 'Private Pastes'),
    ('/public_pastes', 'Public Pastes'),
    ('/audit', 'Audit'),
])
def test_page(path, text):
    r = requests.get(URL + path)

    assert r.status_code == 200
    assert r.headers['Content-Type'] == 'text/html; charset=utf-8'
    assert text in r.text

def test_unknown_page():
    assert requests.get(URL + '/nope').status_code == 404

def test_static_file():
    assert requests.get(URL + '/static/favicon.ico').status_code == 200

def test_graphiql_page_needs_the_cookie():
    headers = {'Accept': 'text/html'}
    query = {'query': '{ pastes { id } }'}

    refused = requests.get(GRAPHIQL_URL, params=query, headers=headers)
    allowed = requests.get(GRAPHIQL_URL, params=query, headers=headers, cookies={'env': 'graphiql:enable'})

    assert 'GraphiQL Access Rejected' in refused.text
    assert allowed.status_code == 200
    assert 'GraphiQL Access Rejected' not in allowed.text

@pytest.mark.parametrize('body, message', [
    ('', 'POST body sent invalid JSON.'),
    ('{', 'POST body sent invalid JSON.'),
    ('null', 'GraphQL params should be a dict. Received None.'),
    ('5', 'GraphQL params should be a dict. Received 5.'),
    ('[]', 'Received an empty list in the batch request.'),
    ('{}', 'Must provide query string.'),
    ('{"query": null}', 'Must provide query string.'),
    ('{"query": 5}', 'The query must be a string'),
    ('{"query": "{__typename}", "variables": "x"}', 'Variables are invalid JSON.'),
])
def test_graphql_refuses_a_bad_body(body, message):
    r = requests.post(GRAPHQL_URL, data=body, headers={'Content-Type': 'application/json'})

    assert r.status_code == 400
    assert r.json() == {'errors': [{'message': message}]}

@pytest.mark.parametrize('content_type, body', [
    ('application/graphql', '{__typename}'),
    ('application/x-www-form-urlencoded', 'query={__typename}'),
])
def test_graphql_body_formats(content_type, body):
    r = requests.post(GRAPHQL_URL, data=body, headers={'Content-Type': content_type})

    assert r.json() == {'data': {'__typename': 'Query'}}

@pytest.mark.parametrize('request_options', [
    {'method': 'GET', 'params': {'query': '{ pastes { id } }'}},
    {'method': 'POST', 'data': {'query': '{ pastes { id } }'}},
    {'method': 'POST', 'data': '{ pastes { id } }', 'headers': {'Content-Type': 'application/graphql'}},
])
def test_resolvers_refuse_a_request_without_json(request_options):
    r = requests.request(url=GRAPHQL_URL, **request_options)

    assert r.status_code == 200
    assert r.json()['data'] == {'pastes': None}
    assert r.json()['errors'][0]['message'] == (
        '415 Unsupported Media Type: Did not attempt to load JSON data '
        "because the request Content-Type was not 'application/json'."
    )

def test_graphql_refuses_other_methods():
    r = requests.put(GRAPHQL_URL)

    assert r.status_code == 405
    assert r.headers['Allow'] == 'GET, POST'

@pytest.mark.parametrize('parts, size, status_code', [
    (1000, 1, 400),
    (1001, 1, 413),
    (1, 500000, 400),
    (1, 500001, 413),
])
def test_multipart_form_limits(parts, size, status_code):
    fields = {'field%d' % number: (None, 'x' * size) for number in range(parts)}
    r = requests.post(GRAPHQL_URL, files=fields)

    assert r.status_code == status_code
    assert data('{ users(id: 1) { id } }') == {'users': [{'id': '1'}]}

def test_unknown_field():
    r = graph_query(GRAPHQL_URL, '{ nope }')

    assert r.status_code == 400
    assert r.json()['errors'][0]['message'] == 'Cannot query field "nope" on type "Query".'

def test_wrong_argument_type():
    r = graph_query(GRAPHQL_URL, '{ pastes(limit: "a") { id } }')

    assert r.status_code == 400
    assert 'Expected type "Int", found "a"' in r.json()['errors'][0]['message']

def test_variables():
    title = str(uuid.uuid4())
    r = requests.post(GRAPHQL_URL, json={
        'query': 'mutation M($t: String) { createPaste(title: $t, content: "") { paste { title content burn } } }',
        'variables': {'t': title},
        'operationName': 'M',
    })

    assert r.json()['data']['createPaste']['paste'] == {'title': title, 'content': '', 'burn': False}

def test_paste_and_its_owner():
    paste_id = create_paste(str(uuid.uuid4()))
    owner = data('{ paste(id: %s) { owner { id name paste { id } pastes { id owner { name } } } } }' % paste_id)['paste']['owner']

    assert owner['name'] == 'DVGAUser'
    assert {'id': paste_id} in owner['paste']
    assert {'id': paste_id, 'owner': {'name': 'DVGAUser'}} in owner['pastes']

def test_paste_by_title():
    title = str(uuid.uuid4())
    paste_id = create_paste(title)

    assert data('{ paste(title: "%s") { id title } }' % title)['paste'] == {'id': paste_id, 'title': title}

def test_unknown_paste():
    assert data('{ paste(id: 99999) { id } }') == {'paste': None}

def test_filter_pastes():
    title = str(uuid.uuid4())
    create_paste(title)

    assert data('{ pastes(public: true, filter: "%s") { title } }' % title)['pastes'] == [{'title': title}]

def test_edit_and_delete_paste():
    paste_id = create_paste('before')
    data('mutation { editPaste(id: %s, title: "after") { paste { id } } }' % paste_id)

    assert data('{ paste(id: %s) { title content } }' % paste_id)['paste'] == {'title': 'after', 'content': 'Test'}
    assert data('mutation { deletePaste(id: %s) { result } }' % paste_id)['deletePaste']['result'] is True
    assert data('{ paste(id: %s) { id } }' % paste_id) == {'paste': None}

def test_search_returns_both_types():
    title = 'admin ' + str(uuid.uuid4())
    create_paste(title)
    found = data('{ search(keyword: "admin") { __typename ... on PasteObject { title } ... on UserObject { username } } }')['search']

    assert {'__typename': 'PasteObject', 'title': title} in found
    assert {'__typename': 'UserObject', 'username': 'admin'} in found

def test_username_capitalized():
    assert data('{ users(id: 1) { username(capitalize: true) } }')['users'] == [{'username': 'Admin'}]

@pytest.mark.parametrize('style, network', [('cidr', '127.0.0.1/32'), ('netmask', '255.255.255.255')])
def test_show_network(style, network):
    paste_id = create_paste('network')
    query = '{ paste(id: %s) { ipAddr @show_network(style: "%s") } }' % (paste_id, style)

    assert data(query)['paste']['ipAddr'] == network

def test_duplicate_user_leaves_the_application_usable():
    name = str(uuid.uuid4())[:12]
    query = 'mutation { createUser(userData: {username: "%s", email: "%s", password: "x"}) { user { username } } }' % (name, name)

    assert data(query)['createUser']['user'] == {'username': name}
    assert 'UNIQUE constraint failed' in graph_query(GRAPHQL_URL, query).json()['errors'][0]['message']
    assert data('{ users(id: 1) { id } }') == {'users': [{'id': '1'}]}

@pytest.mark.parametrize('query, message', [
    ('{ systemHealth }', 'Query is on the Deny List.'),
    ('query Other { pastes { id } }', 'Operation Name "Other" is not allowed.'),
    ('{ systemUpdate systemUpdate }', 'Cost of Query is too high.'),
    ('{ pastes ' + '{ owner { pastes ' * 5 + '{ id } ' + '} } ' * 5 + '}', 'Query Depth Exceeded! Deep Recursion Attack Detected.'),
])
def test_expert_mode_refuses(query, message):
    r = graph_query(GRAPHQL_URL, query, headers={'X-DVGA-MODE': 'Expert'})

    assert r.json()['errors'][0]['message'] == '400 Bad Request: ' + message

def test_expert_mode_allows_a_known_operation():
    r = graph_query(GRAPHQL_URL, 'query getPastes { pastes(limit: 1) { __typename } }', headers={'X-DVGA-MODE': 'Expert'})

    assert 'errors' not in r.json()

def test_audits():
    name = 'Audit' + uuid.uuid4().hex
    graph_query(GRAPHQL_URL, 'query %s { pastes(filter: "<b>") { id } }' % name)
    entry = [a for a in data('{ audits { id gqloperation gqlquery timestamp } }')['audits'] if a['gqloperation'] == name][0]
    written = datetime.datetime.fromisoformat(entry['timestamp'])

    assert int(entry['id']) > 0
    assert entry['gqlquery'] == 'query %s { pastes(filter: "<b>") { id } }' % name
    assert abs(written.replace(tzinfo=datetime.timezone.utc).timestamp() - time.time()) < 60

def test_audit_page_escapes_the_query():
    name = 'Audit' + uuid.uuid4().hex
    graph_query(GRAPHQL_URL, 'query %s { pastes(filter: "<b>") { id } }' % name)
    page = requests.get(URL + '/audit').text

    assert 'query %s { pastes(filter: &#34;&lt;b&gt;&#34;) { id } }' % name in page
    assert '"<b>"' not in page

def test_start_over_replaces_the_data():
    title = str(uuid.uuid4())
    create_paste(title)
    assert 'Restored to default state' in requests.get(URL + '/start_over').text

    # Several requests: each one must read the new database.
    for _ in range(3):
        assert data('{ paste(title: "%s") { id } users { username } }' % title) == {
            'paste': None, 'users': [{'username': 'admin'}, {'username': 'operator'}]
        }
    assert create_paste(title)
