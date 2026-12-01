"""Cópia de segurança do banco, segura mesmo com o sistema em uso.

Uso no contêiner: python -m scripts.backup
"""
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def backup(origem, destino, manter=7):
    origem, destino = Path(origem), Path(destino)
    if not origem.is_file():
        raise FileNotFoundError(f'Banco não encontrado: {origem}')
    destino.mkdir(parents=True, exist_ok=True)
    final = destino / f"ifs-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.sqlite3"
    parcial = final.with_suffix('.parcial')
    with closing(sqlite3.connect(origem, timeout=30)) as src, closing(sqlite3.connect(parcial)) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('A cópia não passou na verificação de integridade.')
    parcial.chmod(0o600)
    parcial.replace(final)
    for antigo in sorted(destino.glob('ifs-*.sqlite3'))[:-manter]:
        antigo.unlink()
    return final


if __name__ == '__main__':
    print('Backup criado:', backup(os.getenv('MANAGEMENT_DB', '/app/runtime/management.sqlite3'),
                                    os.getenv('BACKUP_DIR', '/app/backups')))
