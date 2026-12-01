"""Níveis de 1 a 5 mostrados ao estudante no lugar da pontuação bruta."""
import numpy as np
import pytest

from app import main
from app.scoring import LEVEL_LABELS, profile_level, rank_courses, text_level
from tests.test_affinity import make_client


@pytest.mark.parametrize('score, nivel', [
    (-0.2, 1), (0.2799, 1), (0.28, 2), (0.3699, 2), (0.37, 3), (0.3998, 3), (0.4299, 3),
    (0.43, 4), (0.4999, 4), (0.50, 5), (1.0, 5)])
def test_niveis_do_texto(score, nivel):
    assert text_level(score) == {'nivel': nivel, 'rotulo': LEVEL_LABELS[nivel - 1]}


@pytest.mark.parametrize('score, nivel', [
    (0.0, 1), (0.2999, 1), (0.30, 2), (0.4999, 2), (0.50, 3), (0.6999, 3), (0.70, 4), (0.774, 4), (0.85, 5), (1.0, 5)])
def test_niveis_do_perfil(score, nivel):
    assert profile_level(score) == {'nivel': nivel, 'rotulo': LEVEL_LABELS[nivel - 1]}


def test_aviso_aparece_exatamente_nos_dois_niveis_mais_baixos():
    limite = main.LOW_AFFINITY_THRESHOLD
    assert text_level(limite)['nivel'] == 3 and text_level(limite - 1e-4)['nivel'] == 2


def test_nivel_nao_usa_a_nota_relativa_do_hibrido():
    # O primeiro colocado tem nota relativa 1,0 mesmo sendo distante: o nível precisa mostrar a distância real.
    cursos = [{'id_oferta': str(i), 'id_perfil': str(i), 'nome': str(i)} for i in range(2)]
    vetores = {'descricao': np.array([[0.2, 0.98], [0.1, 0.99]], dtype=np.float32)}
    perfis = {'0': {'R': 1.0}, '1': {'S': 1.0}}
    primeiro = rank_courses(np.array([1., 0.]), cursos, vetores, {'descricao': 1.0},
                            riasec_user={'R': 1.0, 'I': 0.5}, riasec_courses=perfis)[0]
    assert primeiro['score'] == 1.0
    assert primeiro['nivel_texto']['nivel'] == 1 and primeiro['nivel_perfil']['nivel'] == 5


def test_cada_modo_traz_so_os_niveis_que_usou(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    texto = client.post('/recommend', json={'interesses': 'programação e tecnologia', 'limite': 1}).json()
    assert texto['afinidade']['nivel'] == 5
    assert texto['resultados'][0]['nivel_texto']['nivel'] == 5 and 'nivel_perfil' not in texto['resultados'][0]
    itens = main.riasec_questionnaire()['itens']
    client.post('/api/alunos/riasec', json={'respostas': {i['id']: (5 if i['tipo'] == 'S' else 1) for i in itens}})
    perfil = client.post('/recommend', json={'limite': 1}).json()
    assert perfil['afinidade']['nivel'] is None
    assert 'nivel_perfil' in perfil['resultados'][0] and 'nivel_texto' not in perfil['resultados'][0]


def test_local_de_hospedagem_vem_da_configuracao(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    monkeypatch.delenv('HOSPEDAGEM', raising=False)
    assert client.get('/metadata').json()['hospedagem'] is None
    monkeypatch.setenv('HOSPEDAGEM', 'na Oracle Cloud (OCI)')
    assert client.get('/metadata').json()['hospedagem'] == 'na Oracle Cloud (OCI)'
