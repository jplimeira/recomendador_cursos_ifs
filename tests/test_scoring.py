import numpy as np
import pytest
from app.scoring import DEFAULT_WEIGHTS, rank_courses, validate_weights


def test_weights_are_valid():
    assert sum(validate_weights(DEFAULT_WEIGHTS).values()) == pytest.approx(1)
    with pytest.raises(ValueError):
        validate_weights({**DEFAULT_WEIGHTS, 'descricao': .99})
    with pytest.raises(ValueError):
        validate_weights({**DEFAULT_WEIGHTS, 'descricao': -0.01})


def test_ranking_filters_and_explanations():
    courses = [
        {'id_oferta': 'a', 'nome': 'A', 'campus': 'X', 'nivel': 'Graduação'},
        {'id_oferta': 'b', 'nome': 'B', 'campus': 'Y', 'nivel': 'Técnico'},
    ]
    vectors = {field: np.array([[1., 0.], [0., 1.]], dtype=np.float32) for field in DEFAULT_WEIGHTS}
    results = rank_courses(np.array([1., 0.]), courses, vectors, DEFAULT_WEIGHTS)
    assert [r['id_oferta'] for r in results] == ['a', 'b']
    assert results[0]['score'] == pytest.approx(1)
    assert len(results[0]['detalhamento']) == 6
    assert [r['id_oferta'] for r in rank_courses(np.array([1., 0.]), courses, vectors, DEFAULT_WEIGHTS, campus='Y')] == ['b']
    assert rank_courses(np.array([1., 0.]), courses, vectors, DEFAULT_WEIGHTS, campus='Z') == []
    assert len(rank_courses(np.array([1., 0.]), courses, vectors, DEFAULT_WEIGHTS, limite=1)) == 1


def test_stable_tie_break():
    courses = [{'id_oferta': str(i), 'campus': 'X', 'nivel': 'T'} for i in range(3)]
    vectors = {field: np.ones((3, 2), dtype=np.float32) for field in DEFAULT_WEIGHTS}
    assert [x['id_oferta'] for x in rank_courses(np.ones(2), courses, vectors, DEFAULT_WEIGHTS)] == ['0', '1', '2']


def test_group_same_course_across_campi():
    courses = [
        {'id_oferta': 'a1', 'id_perfil': 'P1', 'nome': 'A', 'campus': 'Propriá', 'nivel': 'Graduação', 'duracao': '3 anos'},
        {'id_oferta': 'a2', 'id_perfil': 'P1', 'nome': 'A', 'campus': 'Aracaju', 'nivel': 'Graduação', 'duracao': '3 anos'},
        {'id_oferta': 'b1', 'id_perfil': 'P2', 'nome': 'B', 'campus': 'Aracaju', 'nivel': 'Graduação', 'duracao': '3 anos'},
        {'id_oferta': 'c1', 'id_perfil': 'P3', 'nome': 'C', 'campus': 'Lagarto', 'nivel': 'Graduação', 'duracao': '3 anos'},
        {'id_oferta': 'a3', 'id_perfil': 'P1', 'nome': 'A', 'campus': 'Lagarto', 'nivel': 'Graduação', 'duracao': '3 anos'},
    ]
    vectors = {f: np.array([[1., 0.], [1., 0.], [.8, .6], [0., 1.], [1., 0.]], dtype=np.float32) for f in DEFAULT_WEIGHTS}
    q = np.array([1., 0.])
    plain = rank_courses(q, courses, vectors, DEFAULT_WEIGHTS, limite=3)
    assert [r['nome'] for r in plain] == ['A', 'A', 'A']  # sem agrupar, o mesmo curso ocupa as 3 vagas
    grouped = rank_courses(q, courses, vectors, DEFAULT_WEIGHTS, limite=3, agrupar=True)
    assert [r['nome'] for r in grouped] == ['A', 'B', 'C']
    assert grouped[0]['campi'] == ['Aracaju', 'Lagarto', 'Propriá']
    assert [o['id_oferta'] for o in grouped[0]['ofertas']] == ['a2', 'a3', 'a1']
    assert grouped[1]['campi'] == ['Aracaju']
    # o filtro de campus continua valendo: só entram as ofertas daquele campus
    only = rank_courses(q, courses, vectors, DEFAULT_WEIGHTS, campus='Lagarto', agrupar=True)
    assert [(r['nome'], r['campi']) for r in only] == [('A', ['Lagarto']), ('C', ['Lagarto'])]


def test_group_separates_levels_of_same_profile():
    courses = [
        {'id_oferta': 'q1', 'id_perfil': 'Q', 'nome': 'Química', 'campus': 'Aracaju', 'nivel': 'Técnico Subsequente'},
        {'id_oferta': 'q2', 'id_perfil': 'Q', 'nome': 'Química', 'campus': 'Aracaju', 'nivel': 'Graduação'},
    ]
    vectors = {f: np.array([[1., 0.], [1., 0.]], dtype=np.float32) for f in DEFAULT_WEIGHTS}
    res = rank_courses(np.array([1., 0.]), courses, vectors, DEFAULT_WEIGHTS, agrupar=True)
    assert len(res) == 2
