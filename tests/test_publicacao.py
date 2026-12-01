"""Comportamentos necessários para publicar o sistema na internet."""
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Lock

import numpy as np
import pytest
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app import main

STUDENT = {'name': 'Aluno Teste', 'email': 'aluno@example.com', 'password': 'SenhaTeste123!', 'consent': True}


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'MANAGEMENT_DB', str(tmp_path / 'management.sqlite3'))
    monkeypatch.setattr(main, 'LOGIN_ATTEMPTS', {})
    monkeypatch.setenv('GESTAO_USER', 'gestao')
    monkeypatch.setenv('GESTAO_PASSWORD', 'senha-forte-de-teste')
    main.init_management()
    payload, courses = main.load_courses()
    monkeypatch.setattr(main, 'courses', courses)
    monkeypatch.setattr(main, 'institution_metadata', payload)
    monkeypatch.setattr(main, 'course_vectors', {
        f: np.tile(np.array([[1., 0.]], dtype=np.float32), (len(courses), 1)) for f in main.FIELD_WEIGHTS})
    monkeypatch.setattr(main, 'inference_slots', BoundedSemaphore(2))
    return monkeypatch


class SlowModel:
    def __init__(self):
        self.lock, self.active, self.peak = Lock(), 0, 0

    def encode(self, texts, **kwargs):
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
        time.sleep(0.1)
        with self.lock:
            self.active -= 1
        return np.array([[1., 0.] for _ in texts], dtype=np.float32)


def test_turma_inteira_e_atendida_com_no_maximo_duas_inferencias(ambiente):
    model = SlowModel()
    ambiente.setattr(main, 'model', model)
    client = TestClient(main.app)
    assert client.post('/api/alunos/cadastro', json=STUDENT).status_code == 201
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda _: client.post('/recommend', json={'interesses': 'tecnologia e programação'}).status_code, range(12)))
    assert codes == [200] * 12
    assert model.peak <= 2


def test_fila_cheia_por_tempo_demais_responde_503(ambiente):
    ambiente.setattr(main, 'model', SlowModel())
    ambiente.setattr(main, 'INFERENCE_WAIT_SECONDS', 0.05)
    slots = BoundedSemaphore(1)
    slots.acquire()
    ambiente.setattr(main, 'inference_slots', slots)
    client = TestClient(main.app)
    client.post('/api/alunos/cadastro', json=STUDENT)
    res = client.post('/recommend', json={'interesses': 'tecnologia e programação'})
    assert res.status_code == 503 and res.headers['retry-after'] == '2'


def test_basic_tem_o_mesmo_bloqueio_do_formulario(ambiente):
    client = TestClient(main.app)
    codes = [client.get('/api/gestao/dashboard', auth=('gestao', f'x{i}')).status_code for i in range(10)]
    assert codes == [401] * 8 + [429] * 2
    # O bloqueio vale para as duas portas: nem a senha certa entra até o prazo passar.
    assert client.get('/api/gestao/dashboard', auth=('gestao', 'senha-forte-de-teste')).status_code == 429
    assert client.post('/api/gestao/login', json={'username': 'gestao', 'password': 'senha-forte-de-teste'}).status_code == 429


def test_bloqueio_nao_derruba_gestor_ja_conectado(ambiente):
    gestor, invasor = TestClient(main.app), TestClient(main.app)
    assert gestor.post('/api/gestao/login', json={'username': 'gestao', 'password': 'senha-forte-de-teste'}).status_code == 200
    for i in range(10):
        invasor.get('/api/gestao/dashboard', auth=('gestao', f'x{i}'))
    assert gestor.get('/api/gestao/dashboard').status_code == 200


def test_login_atras_do_proxy_https(ambiente):
    headers = {'Origin': 'https://guia.example.com', 'Host': 'guia.example.com', 'X-Forwarded-Proto': 'https'}
    client = TestClient(ProxyHeadersMiddleware(main.app, trusted_hosts='*'))
    res = client.post('/api/alunos/cadastro', json=STUDENT, headers=headers)
    assert res.status_code == 201 and 'secure' in res.headers['set-cookie'].lower()
    outro = {**headers, 'Origin': 'https://site-malicioso.example.com'}
    assert client.post('/api/alunos/login', json=STUDENT, headers=outro).status_code == 403


def test_contato_de_privacidade_vem_da_configuracao(ambiente):
    ambiente.setattr(main, 'model', SlowModel())
    ambiente.setenv('PRIVACY_CONTACT', 'contato@example.com')
    assert TestClient(main.app).get('/metadata').json()['contato_privacidade'] == 'contato@example.com'


def test_backup_copia_os_dados_e_remove_os_antigos(tmp_path):
    from scripts.backup import backup
    origem, destino = tmp_path / 'banco.sqlite3', tmp_path / 'copias'
    db = sqlite3.connect(origem)
    db.execute('CREATE TABLE t(x)')
    db.execute('INSERT INTO t VALUES (42)')
    db.commit()
    destino.mkdir()
    for dia in range(1, 10):
        (destino / f'ifs-2020010{dia}-030000.sqlite3').write_text('antigo')
    (destino / 'anotacoes.txt').write_text('não apagar')
    novo = backup(origem, destino, manter=7)
    copia = sqlite3.connect(novo)
    assert copia.execute('SELECT x FROM t').fetchone()[0] == 42
    copia.close()
    db.close()
    assert len(list(destino.glob('ifs-*.sqlite3'))) == 7 and novo.exists()
    assert (destino / 'anotacoes.txt').exists()


def test_backup_de_banco_inexistente_falha(tmp_path):
    from scripts.backup import backup
    with pytest.raises(FileNotFoundError):
        backup(tmp_path / 'nao-existe.sqlite3', tmp_path / 'copias')
