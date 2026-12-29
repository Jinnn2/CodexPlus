"""P17 sidebar. Persist only user-chosen visual overrides, keyed by stable IDs."""
import contextlib
import sqlite3
import sys

import p16
import p11
import p98
import sessions16
import approval16


class Store(sessions16.Store):
    roles17 = True

    def read_roles(self):
        path = self.root / 'roles17.sqlite'
        try:
            if not path.exists():
                return {}
            with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=.2)) as db:
                return dict(db.execute('SELECT id, role FROM roles'))
        except (OSError, sqlite3.Error):
            # A display-only database must never block the window or the inbox.
            if not getattr(self,'_role_warning',False):
                print('角色存储暂不可读，暂用自动标注。',flush=True)
                self._role_warning=True
            return {}

    def set_roles(self, ids, role):
        if role not in ('auto','plan','work','review','none'):
            raise ValueError('未知角色')
        if not isinstance(ids,list) or not ids or not all(isinstance(i,str) for i in ids):
            raise ValueError('请选择会话')
        index = self.directory()
        if any(i not in index or index[i]['archived'] for i in ids):
            raise ValueError('会话已变化，请重新选择')
        with contextlib.closing(sqlite3.connect(self.root/'roles17.sqlite')) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS roles(id TEXT PRIMARY KEY,role TEXT NOT NULL)')
            if role == 'auto':
                db.executemany('DELETE FROM roles WHERE id=?', [(i,) for i in ids])
            else:
                db.executemany('INSERT OR REPLACE INTO roles VALUES(?,?)', [(i,role) for i in ids])


class Desktop(p16.Desktop):
    version_label = 'P17'
    store_class = Store


if __name__ == '__main__':
    if sys.argv[1:] == ['--check']:
        sessions16.install()
        p98.launcher.check('P17')
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p98.run(desktop=Desktop,host=p11.window)
    elif not sys.argv[1:]:
        sys.exit(approval16.supervise(__file__))
    else:
        raise SystemExit('Unsupported arguments')
