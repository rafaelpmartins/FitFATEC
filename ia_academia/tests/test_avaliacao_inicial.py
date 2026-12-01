"""Primeiro acesso: perguntas obrigatórias, revisão e persistência autorizada."""
import unittest

from avaliacao_inicial import (
    ETAPAS, atualizar_estado, criar_estado, opcoes, precisa_configurar,
    pronto_para_salvar, responder,
)


class AvaliacaoInicialTest(unittest.TestCase):
    def responder_etapa(self, estado, mensagem):
        return responder(estado, mensagem)

    def preencher_ate_data(self, estado):
        for mensagem, etapa in (
            ('Estou começando', 'objetivo'),
            ('Emagrecer', 'frequencia'),
            ('3 dias por semana', 'duracao'),
            ('45 minutos', 'nascimento'),
        ):
            _, acao, estado = self.responder_etapa(estado, mensagem)
            self.assertEqual(acao, 'continuar')
            self.assertEqual(estado['etapa'], etapa)
        return estado

    def test_pergunta_obrigatoriamente_todas_as_etapas_na_ordem(self):
        estado = criar_estado({})
        self.assertEqual(estado['etapa'], 'experiencia')
        self.assertEqual(estado['pendentes'], list(ETAPAS))
        estado = self.preencher_ate_data(estado)
        _, _, estado = responder(estado, '12/05/1995')
        self.assertEqual(estado['etapa'], 'personalidade')
        _, _, estado = responder(estado, 'Maromba')
        self.assertEqual(estado['etapa'], 'confirmacao')
        self.assertEqual(estado['respondidas'], list(ETAPAS))
        self.assertTrue(pronto_para_salvar(estado))
        _, acao, _ = responder(estado, 'Confirmar e salvar')
        self.assertEqual(acao, 'confirmar')

    def test_perfil_com_dados_existentes_ainda_recebe_todas_as_perguntas(self):
        existente = {
            'nivel': 'Avançado', 'objetivo': 'Ganhar massa muscular',
            'treinos_semana': 5, 'minutos_por_sessao': 60,
            'data_nascimento': '1990-01-01', 'personalidade': 'maromba',
        }
        estado = criar_estado(existente)
        self.assertEqual(estado['pendentes'], list(ETAPAS))
        self.assertTrue(all(valor is None for valor in estado['dados'].values()))

    def test_data_de_nascimento_nao_pode_ser_pulada(self):
        estado = self.preencher_ate_data(criar_estado({}))
        self.assertEqual(opcoes(estado), [])
        mensagem, acao, estado = responder(estado, 'Não informar agora')
        self.assertEqual(acao, 'continuar')
        self.assertEqual(estado['etapa'], 'nascimento')
        self.assertIn('obrigatória', mensagem)
        self.assertIsNone(estado['dados']['data_nascimento'])

    def test_duracao_precisa_ser_respondida_mesmo_quando_escolhe_decidir_depois(self):
        estado = criar_estado({})
        for mensagem in ('Estou começando', 'Emagrecer', '3 dias por semana'):
            _, _, estado = responder(estado, mensagem)
        self.assertEqual(estado['etapa'], 'duracao')
        _, _, estado = responder(estado, 'Prefiro decidir a cada treino')
        self.assertEqual(estado['etapa'], 'nascimento')
        _, _, estado = responder(estado, '12/05/1995')
        _, _, estado = responder(estado, 'Maromba')
        self.assertTrue(pronto_para_salvar(estado))
        self.assertIsNone(estado['dados']['minutos_por_sessao'])

    def test_pular_nao_avanca_nem_libera_confirmacao(self):
        estado = criar_estado({})
        mensagem, acao, estado = responder(estado, 'Pular por agora')
        self.assertEqual(acao, 'continuar')
        self.assertEqual(estado['etapa'], 'experiencia')
        self.assertFalse(pronto_para_salvar(estado))
        self.assertNotIn('Pular por agora', [item['valor'] for item in opcoes(estado)])

    def test_confirmacao_manipulada_nao_autoriza_gravacao(self):
        estado = criar_estado({})
        estado['etapa'] = 'confirmacao'
        mensagem, acao, estado = responder(estado, 'Confirmar e salvar')
        self.assertEqual(acao, 'continuar')
        self.assertEqual(estado['etapa'], 'experiencia')
        self.assertFalse(pronto_para_salvar(estado))
        self.assertIn('experiência', mensagem)

    def test_menor_nao_pode_escolher_personalidade_mais_18(self):
        estado = self.preencher_ate_data(criar_estado({}))
        _, _, estado = responder(estado, '19/11/2010')
        self.assertEqual(estado['etapa'], 'personalidade')
        mensagem, acao, estado = responder(estado, 'Sem filtro (+18)')
        self.assertEqual(acao, 'continuar')
        self.assertEqual(estado['etapa'], 'personalidade')
        self.assertNotEqual(estado['dados'].get('personalidade'), 'ofensiva')
        self.assertIn('maiores de 18', mensagem)

    def test_personalidade_mais_18_aceita_idade_depois_da_data_obrigatoria(self):
        estado = self.preencher_ate_data(criar_estado({}))
        _, _, estado = responder(estado, '19/11/1995')
        _, _, estado = responder(estado, 'Sem filtro (+18)')
        self.assertEqual(estado['etapa'], 'confirmacao')
        self.assertEqual(estado['dados']['personalidade'], 'ofensiva')

    def test_estado_antigo_reinicia_na_primeira_pergunta_obrigatoria(self):
        antigo = {'etapa': 'confirmacao', 'dados': {'objetivo': 'Emagrecimento'}}
        atualizado = atualizar_estado(antigo, {})
        self.assertEqual(atualizado['etapa'], 'experiencia')
        self.assertEqual(atualizado['pendentes'], list(ETAPAS))
        self.assertIsNone(atualizado['dados']['objetivo'])

    def test_perfil_so_e_considerado_configurado_com_data_e_personalidade(self):
        perfil = {'nivel': 'Iniciante', 'objetivo': 'Emagrecimento', 'treinos_semana': 3}
        self.assertTrue(precisa_configurar(perfil))
        perfil.update(data_nascimento='1995-05-12', personalidade='maromba')
        self.assertFalse(precisa_configurar(perfil))

    def test_resposta_vaga_mantem_etapa_e_opcoes(self):
        estado = criar_estado({})
        mensagem, acao, estado = responder(estado, 'não sei dizer')
        self.assertEqual(estado['etapa'], 'experiencia')
        self.assertEqual(acao, 'continuar')
        self.assertIn('opções', mensagem)
        self.assertGreater(len(opcoes(estado)), 1)


if __name__ == '__main__':
    unittest.main()
