"""Fixed entry point for the signed worker. No ambient Python or backend discovery."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'sdk'))
from keyring import cli, set_keyring
from keyring.backend import KeyringBackend
import json
import socket
import struct

class IrnBruBackend(KeyringBackend):
    priority = 1

    def request(self, operation, service, account, value=None):
        data = json.dumps(dict(version=1, op=operation, service=service,
                               account=account, value=value), ensure_ascii=False).encode()
        if len(data) > 262144:
            raise ValueError('Entry exceeds the protocol limit')
        with socket.socket(fileno=3) as channel:
            channel.sendall(struct.pack('!I', len(data)) + data)
            with channel.makefile('rb') as stream:
                size, = struct.unpack('!I', stream.read(4))
                if not 0 < size <= 262144:
                    raise ValueError('Invalid response size')
                reply = json.loads(stream.read(size))
        if reply.get('ok') is not True:
            raise RuntimeError(reply.get('error', 'IrnBru denied the request'))
        return reply.get('value')

    def get_password(self, service, username):
        return self.request('use', service, username)

    def set_password(self, service, username, password):
        self.request('save', service, username, password)

    def delete_password(self, service, username):
        self.request('delete', service, username)

args = sys.argv[1:]
if args == ['--version']:
    print('keyring 25.7.0')
elif args in ([], ['--help'], ['-h']):
    print('Usage: keyring {get,set,del} SERVICE ACCOUNT')
elif len(args) == 3 and args[0] in ('get', 'set', 'del') and all(v and not v.startswith('-') for v in args[1:]):
    os.set_inheritable(3, False)
    set_keyring(IrnBruBackend())
    try:
        cli.main(args)
    except (RuntimeError, ValueError, OSError) as error:
        sys.exit(str(error))
else:
    sys.exit('Expected keyring {get,set,del} SERVICE ACCOUNT')
