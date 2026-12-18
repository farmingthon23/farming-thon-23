"""Local synthetic repository; not an authentication provider."""
import sqlite3, json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
class DemoRepo:
    def __init__(self):
        self.db=sqlite3.connect(':memory:',check_same_thread=False)
        self.db.execute('create table profile (guardian text, child text, consent integer, support_filter integer, nonce blob, score blob, sessions text, primary key(guardian,child))')
        self.key=AESGCM.generate_key(bit_length=256)
    def put(self, guardian, child, consent, support_filter, score, sessions):
        nonce=os.urandom(12); aad=json.dumps([guardian,child]).encode()
        ct=AESGCM(self.key).encrypt(nonce,json.dumps(score).encode(),aad)
        self.db.execute('insert or replace into profile values (?,?,?,?,?,?,?)',(guardian,child,int(consent),int(support_filter),nonce,ct,json.dumps(sessions))); self.db.commit()
    def revoke(self,guardian,child):
        self.db.execute('update profile set consent=0 where guardian=? and child=?',(guardian,child)); self.db.commit()
    def get(self,guardian,child):
        row=self.db.execute('select consent,support_filter,nonce,score,sessions from profile where guardian=? and child=?',(guardian,child)).fetchone()
        if not row or row[:2]!=(1,1): return None
        try:
            score=json.loads(AESGCM(self.key).decrypt(row[2],row[3],json.dumps([guardian,child]).encode()))
            sessions=json.loads(row[4]); return score,sessions if all(s.get('child_id')==child for s in sessions) else []
        except Exception: return None
