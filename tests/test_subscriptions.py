import json
import os
import socket
import struct
import uuid

import pytest

from common import IP, PORT, GRAPHQL_URL, graph_query

class Client:
    """The part of the WebSocket protocol that these tests need."""

    def __init__(self):
        self.socket = socket.create_connection((IP, int(PORT)), timeout=10)
        self.socket.sendall('\r\n'.join([
            'GET /subscriptions HTTP/1.1',
            'Host: {}:{}'.format(IP, PORT),
            'Upgrade: websocket',
            'Connection: Upgrade',
            'Sec-WebSocket-Version: 13',
            'Sec-WebSocket-Key: +onQ3ZxjWlkNa0na6ydhNg==',
            'Sec-WebSocket-Protocol: graphql-ws',
            '', ''
        ]).encode())
        self.handshake = b''
        while not self.handshake.endswith(b'\r\n\r\n'):
            self.handshake += self.read(1)

    def read(self, size):
        result = b''
        while len(result) < size:
            chunk = self.socket.recv(size - len(result))
            assert chunk, 'The server closed the connection'
            result += chunk
        return result

    def send(self, message):
        content = json.dumps(message).encode()
        mask = os.urandom(4)
        masked = bytes(c ^ mask[i % 4] for i, c in enumerate(content))
        self.socket.sendall(b'\x81\xfe' + struct.pack('>H', len(content)) + mask + masked)

    def receive(self):
        size = self.read(2)[1]
        if size == 126:
            size = struct.unpack('>H', self.read(2))[0]
        return json.loads(self.read(size))

@pytest.fixture
def client():
    client = Client()
    yield client
    client.socket.close()

def test_handshake(client):
    assert client.handshake.startswith(b'HTTP/1.1 101 Switching Protocols\r\n')
    assert b'Sec-WebSocket-Protocol: graphql-ws\r\n' in client.handshake

def test_subscription_receives_a_new_paste(client):
    title = str(uuid.uuid4())
    client.send({'type': 'connection_init', 'payload': {}})
    assert client.receive() == {'type': 'connection_ack'}

    client.send({'id': '1', 'type': 'start', 'payload': {'query': 'subscription Watch { paste { title owner { name } } }'}})

    # The server handles messages in order. The second answer shows that the subscription is active.
    client.send({'type': 'connection_init', 'payload': {}})
    assert client.receive() == {'type': 'connection_ack'}

    graph_query(GRAPHQL_URL, 'mutation { createPaste(title: "%s", content: "Test") { paste { id } } }' % title)

    assert client.receive() == {
        'id': '1', 'type': 'data', 'payload': {'data': {'paste': {'title': title, 'owner': {'name': 'DVGAUser'}}}}
    }

def test_subscription_is_audited(client):
    name = 'Watch' + uuid.uuid4().hex
    client.send({'type': 'connection_init', 'payload': {}})
    client.send({'id': '1', 'type': 'start', 'payload': {'query': 'subscription %s { paste { id } }' % name}})
    client.send({'type': 'connection_init', 'payload': {}})
    assert [client.receive(), client.receive()] == [{'type': 'connection_ack'}] * 2

    audits = graph_query(GRAPHQL_URL, '{ audits { gqloperation } }').json()['data']['audits']
    assert {'gqloperation': name} in audits
