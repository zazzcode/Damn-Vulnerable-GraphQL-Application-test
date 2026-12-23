import requests

from common import URL, GRAPHQL_URL, graph_query

INTROSPECTION = """
query {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
    directives { name locations args { ...Value } }
    types {
      kind
      name
      fields { name args { ...Value } type { ...Type } }
      inputFields { ...Value }
      possibleTypes { name }
    }
  }
}
fragment Value on __InputValue { name defaultValue type { ...Type } }
fragment Type on __Type { kind name ofType { kind name ofType { kind name } } }
"""

# One line for each field that a client can use.
EXPECTED = """
AuditObject.gqloperation: String
AuditObject.gqlquery: String
AuditObject.id: ID!
AuditObject.timestamp: DateTime
CreatePaste.paste: PasteObject
CreateUser.user: UserObject
DeletePaste.result: Boolean
EditPaste.paste: PasteObject
ImportPaste.result: String
Login.accessToken: String
Login.refreshToken: String
Mutations.createPaste(burn: Boolean = false, content: String, public: Boolean = true, title: String): CreatePaste
Mutations.createUser(userData: UserInput!): CreateUser
Mutations.deletePaste(id: Int): DeletePaste
Mutations.editPaste(content: String, id: Int, title: String): EditPaste
Mutations.importPaste(host: String!, path: String!, port: Int, scheme: String!): ImportPaste
Mutations.login(password: String, username: String): Login
Mutations.uploadPaste(content: String!, filename: String!): UploadPaste
OwnerObject.id: ID!
OwnerObject.name: String
OwnerObject.paste: [PasteObject]
OwnerObject.pastes: [PasteObject]
PasteObject.burn: Boolean
PasteObject.content: String
PasteObject.id: ID!
PasteObject.ipAddr: String
PasteObject.owner: OwnerObject
PasteObject.ownerId: Int
PasteObject.public: Boolean
PasteObject.title: String
PasteObject.userAgent: String
Query.audits: [AuditObject]
Query.deleteAllPastes: Boolean
Query.me(token: String): UserObject
Query.paste(id: Int, title: String): PasteObject
Query.pastes(filter: String, limit: Int, public: Boolean): [PasteObject]
Query.readAndBurn(id: Int): PasteObject
Query.search(keyword: String): [SearchResult]
Query.systemDebug(arg: String): String
Query.systemDiagnostics(cmd: String, password: String, username: String): String
Query.systemHealth: String
Query.systemUpdate: String
Query.users(id: Int): [UserObject]
SearchResult = PasteObject | UserObject
Subscription.paste(id: Int, title: String): PasteObject
UploadPaste.content: String
UploadPaste.filename: String
UploadPaste.result: String
UserInput.email: String!
UserInput.password: String!
UserInput.username: String!
UserObject.id: ID!
UserObject.password: String!
UserObject.username(capitalize: Boolean): String
""".strip().splitlines()

def type_name(t):
    if t['kind'] == 'NON_NULL':
        return type_name(t['ofType']) + '!'
    if t['kind'] == 'LIST':
        return '[' + type_name(t['ofType']) + ']'
    return t['name']

def value(v):
    default = '' if v['defaultValue'] is None else ' = ' + v['defaultValue']
    return v['name'] + ': ' + type_name(v['type']) + default

def arguments(args):
    return '(' + ', '.join(sorted(value(a) for a in args)) + ')' if args else ''

def read_schema():
    requests.get(URL + '/difficulty/easy')
    return graph_query(GRAPHQL_URL, INTROSPECTION).json()['data']['__schema']

def test_schema_types_and_fields():
    lines = []
    for t in read_schema()['types']:
        if t['name'].startswith('__'):
            continue
        for f in t['fields'] or []:
            lines.append(t['name'] + '.' + f['name'] + arguments(f['args']) + ': ' + type_name(f['type']))
        for f in t['inputFields'] or []:
            lines.append(t['name'] + '.' + value(f))
        if t['possibleTypes']:
            lines.append(t['name'] + ' = ' + ' | '.join(sorted(p['name'] for p in t['possibleTypes'])))

    assert sorted(lines) == EXPECTED

def test_schema_roots():
    schema = read_schema()

    assert schema['queryType']['name'] == 'Query'
    assert schema['mutationType']['name'] == 'Mutations'
    assert schema['subscriptionType']['name'] == 'Subscription'

def test_schema_directives():
    directives = {d['name']: (arguments(d['args']), d['locations']) for d in read_schema()['directives']}

    assert directives == {
        'show_network': ('(style: String!)', ['FIELD', 'FRAGMENT_SPREAD', 'INLINE_FRAGMENT']),
        'skip': ('(if: Boolean!)', ['FIELD', 'FRAGMENT_SPREAD', 'INLINE_FRAGMENT']),
        'deprecated': ('(reason: String = "No longer supported")', ['FIELD_DEFINITION', 'ENUM_VALUE']),
    }
