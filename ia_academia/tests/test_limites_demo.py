"""Testa a lógica transacional com um substituto em memória, sem MySQL real."""
import unittest
from limites_demo import reservar_limites


class Banco:
    def __init__(self):
        self.dados = {}
    def conectar(self):
        return Conexao(self)


class Conexao:
    def __init__(self, banco):
        self.banco = banco
        self.dados = banco.dados.copy()
    def cursor(self):
        return self
    def execute(self, sql, args):
        if sql.startswith('INSERT'):
            self.dados.setdefault(args, 0)
        elif sql.startswith('SELECT'):
            self.resultado = (self.dados[args],)
        elif sql.startswith('UPDATE'):
            self.dados[args] += 1
        else:
            raise AssertionError(sql)
    def fetchone(self):
        return self.resultado
    def commit(self):
        self.banco.dados = self.dados.copy()
    def rollback(self):
        self.dados = self.banco.dados.copy()
    def close(self):
        pass


class TestLimitesDemo(unittest.TestCase):
    def test_global_compartilhado(self):
        banco = Banco()
        for uid in [1, 2]:
            self.assertTrue(reservar_limites(banco.conectar, [('global', 60, 2), (f'user:{uid}', 60, 1)], agora=120))
        self.assertFalse(reservar_limites(banco.conectar, [('global', 60, 2), ('user:3', 60, 1)], agora=120))
        self.assertTrue(reservar_limites(banco.conectar, [('global', 60, 2), ('user:3', 60, 1)], agora=180))
    def test_rollback_se_usuario_excede(self):
        banco = Banco()
        regras = [('a-global', 60, 4), ('b-user', 60, 1)]
        self.assertTrue(reservar_limites(banco.conectar, regras, agora=120))
        self.assertFalse(reservar_limites(banco.conectar, regras, agora=120))
        self.assertEqual(banco.dados[('a-global', 120)], 1)
    def test_zero_desliga_sem_conexao(self):
        self.assertFalse(reservar_limites(lambda: self.fail('não deve conectar'), [('global', 60, 0)]))
