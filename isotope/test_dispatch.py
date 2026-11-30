"""Exercise upstream command dispatch with a synthetic helper over the inherited socket."""
import json
import os
import socket
import struct
import subprocess
import sys

worker = sys.argv[1]
for command, operation, value in [('get','use',None), ('set','save','fixture'), ('del','delete',None)]:
    for allowed in (True, False):
        host, child = socket.socketpair()
        # Give the worker descriptor 3 through posix_spawn, as the signed launcher does.
        read_fd, write_fd = os.pipe()
        stdout, output = os.pipe()
        actions = [(os.POSIX_SPAWN_DUP2,child.fileno(),3), (os.POSIX_SPAWN_DUP2,read_fd,0),
                   (os.POSIX_SPAWN_DUP2,output,1)]
        pid = os.posix_spawn(worker, [worker,command,'deploy','production'], {}, file_actions=actions)
        child.close()
        os.close(read_fd)
        os.close(output)
        os.write(write_fd,b'fixture\n')
        os.close(write_fd)
        with host, host.makefile('rb') as reader:
            host.settimeout(10)
            size, = struct.unpack('!I', reader.read(4))
            assert json.loads(reader.read(size)) == dict(version=1, op=operation, service='deploy',account='production',value=value)
            reply = json.dumps(dict(ok=allowed,value='fixture' if allowed and command=='get' else None,error='fixture denial')).encode()
            host.sendall(struct.pack('!I',len(reply))+reply)
        _, status = os.waitpid(pid,0)
        assert (status == 0) == allowed
        with os.fdopen(stdout,'rb') as stream:
            assert stream.read() == (b'fixture\n' if allowed and command=='get' else b'')
