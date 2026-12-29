"""Connection-scoped JSON-RPC IDs. No method allowlist."""
import threading,uuid
from native10 import Desktop as Base

class Routes:
    def __init__(self):
        self.lock=threading.Lock()
        self.by_client={}
        self.by_wire={}

    def encode(self,msg,front):
        key=msg.get('id')
        p=msg.get('params')
        with self.lock:
            if isinstance(p,dict) and 'requestId' in p and msg['method'] in (
                    'thread/sample/cancel','thread/search/cancel','userVerification/cancel'):
                # An expired cancellation must never target another generation.
                p['requestId']=self.by_client.get((front,p['requestId']),'expired-'+uuid.uuid4().hex)
            if key is None:return None
            wire='desktop-'+uuid.uuid4().hex
            self.by_client[front,key]=wire
            self.by_wire[wire]=(front,key)
            msg['id']=wire
            return wire

    def finish(self,wire):
        with self.lock:
            pair=self.by_wire.pop(wire,None)
            if not pair:return None
            if self.by_client.get(pair)==wire:self.by_client.pop(pair)
            return pair[1]

    def notification(self,method,p,front):
        if method not in ('thread/sample/textDelta','thread/search/partial'):return True
        with self.lock:
            pair=self.by_wire.get(p.get('requestId'))
            if not pair or pair[0] is not front:return False
            p['requestId']=pair[1]
            return True

    def disconnect(self,front,requests):
        with self.lock:
            for wire,pair in list(self.by_wire.items()):
                if pair[0] is front:
                    requests.pop(wire,None)
                    self.by_wire.pop(wire)
                    self.by_client.pop(pair,None)

class Desktop(Base):
    route_ids=True
    def close(self):
        # The WebSocket listener is stopped first by the enclosing relay().
        # Drain its last handler before Native closes the app-server stdin.
        front=self.front
        if front is not None:front.close()
        with self.connection_lock:super().close()

    def __init__(self,app,store):
        self.routes=Routes()
        super().__init__(app,store)
