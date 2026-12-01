import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from flask import session

import servidor
from servidor import app


class TestOnboardingRota(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("servidor.get_db_connection")
    @patch("servidor.buscar_aluno_por_id")
    def test_configuracao_completa_persiste_nascimento_personalidade_e_perfil(
        self, buscar_aluno, conexao
    ):
        incompleto = {
            "id_aluno": 42, "nome": "Conta de teste", "nivel": None,
            "objetivo": None, "treinos_semana": None,
            "minutos_por_sessao": None, "personalidade": None,
            "data_nascimento": None,
        }
        completo = {
            **incompleto, "nivel": "Iniciante", "objetivo": "Emagrecimento",
            "treinos_semana": 3, "minutos_por_sessao": 45,
            "personalidade": "maromba", "data_nascimento": date(1995, 5, 12),
        }
        chamadas = 0

        def carregar_aluno(_id):
            nonlocal chamadas
            chamadas += 1
            # 1 chamada de início + 7 respostas; após o UPDATE, retorna o perfil salvo.
            return completo if chamadas >= 9 else incompleto

        buscar_aluno.side_effect = carregar_aluno
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor
        conexao.return_value = conn
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 42, "nome": "Conta de teste"}

        inicio = self.client.get("/api/kiara/inicio")
        self.assertEqual(inicio.status_code, 200)
        self.assertEqual(inicio.get_json()["etapa"], "experiencia")

        for resposta, etapa in (
            ("Estou começando", "objetivo"),
            ("Emagrecer", "frequencia"),
            ("3 dias por semana", "duracao"),
            ("45 minutos", "nascimento"),
            ("12/05/1995", "personalidade"),
            ("Maromba", "confirmacao"),
        ):
            resp = self.client.post("/api/chat", json={
                "historico": [{"role": "user", "content": resposta}],
            })
            self.assertEqual(resp.status_code, 200, resp.get_json())
            dados = resp.get_json()
            self.assertTrue(dados["avaliacao_pendente"])
            self.assertEqual(dados["etapa"], etapa)

        final = self.client.post("/api/chat", json={
            "historico": [{"role": "user", "content": "Confirmar e salvar"}],
        })
        self.assertEqual(final.status_code, 200, final.get_json())
        resultado = final.get_json()
        self.assertFalse(resultado["avaliacao_pendente"])
        self.assertEqual(resultado["usuario"]["objetivo"], "Emagrecimento")
        self.assertEqual(resultado["usuario"]["personalidade"], "maromba")
        self.assertEqual(resultado["usuario"]["data_nascimento"], "1995-05-12")
        comandos = [chamada.args[0] for chamada in cursor.execute.call_args_list]
        atualizacao = next(q for q in comandos if "UPDATE aluno SET objetivo" in q)
        self.assertIn("data_nascimento = %s", atualizacao)
        self.assertNotIn("COALESCE", atualizacao)
        parametros = next(chamada.args[1] for chamada in cursor.execute.call_args_list
                          if chamada.args[0] == atualizacao)
        self.assertEqual(parametros, (
            "Emagrecimento", "Iniciante", 3, 45, "maromba", "1995-05-12", 42
        ))
        conn.commit.assert_called()

    def test_onboarding_nao_depende_de_javascript_inline(self):
        raiz = Path(__file__).resolve().parents[2]
        pagina = (raiz / "private_pages" / "index.html").read_text(encoding="utf-8")
        visual = (raiz / "public" / "visual.js").read_text(encoding="utf-8")
        self.assertNotIn("<script>", pagina)
        self.assertNotIn("onclick=", pagina)
        self.assertIn("window.enviarKiara = function", visual)
        self.assertIn("[data-kiara-message]", visual)

    def test_telas_de_entrada_nao_exibem_transicao_escura(self):
        raiz = Path(__file__).resolve().parents[2]
        arquivos = [raiz / "public" / "index.html"]
        arquivos += list((raiz / "public" / "pages").glob("*.html"))
        for arquivo in arquivos:
            html = arquivo.read_text(encoding="utf-8")
            if "http-equiv=\"refresh\"" in html:
                self.assertNotIn("bootstrap-loading.css", html, arquivo.name)
                self.assertNotIn("fit-bootstrap-spinner", html, arquivo.name)
                self.assertIn("<a href=", html, arquivo.name)

    @patch("servidor.get_db_connection")
    @patch("servidor.buscar_aluno_por_id")
    def test_nao_gera_plano_antes_de_concluir_configuracao(self, buscar_aluno, conexao):
        buscar_aluno.return_value = {
            "id_aluno": 42, "nivel": None, "objetivo": None,
            "treinos_semana": None, "data_nascimento": None,
            "personalidade": None,
        }
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 42}

        resp = self.client.post("/api/planos/previsualizar", json={})

        self.assertEqual(resp.status_code, 409)
        self.assertIn("configuração inicial", resp.get_json()["erro"])
        conexao.assert_not_called()

    @patch("servidor.get_db_connection")
    @patch("servidor.buscar_aluno_por_id")
    def test_todas_rotas_de_criacao_bloqueiam_perfil_incompleto(self, buscar_aluno, conexao):
        buscar_aluno.return_value = {
            "id_aluno": 42, "nivel": None, "objetivo": None,
            "treinos_semana": None, "data_nascimento": None,
            "personalidade": None,
        }
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 42}

        for rota, corpo in (
            ("/api/planos/salvar", {}),
            ("/api/treinos/salvar-do-chat", {"texto": ""}),
            ("/api/treinos", {}),
            ("/api/treinos/gerar-kiara", {}),
        ):
            with self.subTest(rota=rota):
                resp = self.client.post(rota, json=corpo)
                self.assertEqual(resp.status_code, 409)
        conexao.assert_not_called()

    def test_atalhos_de_treino_sao_ocultos_durante_onboarding(self):
        raiz = Path(__file__).resolve().parents[2]
        pagina = (raiz / "private_pages" / "index.html").read_text(encoding="utf-8")
        visual = (raiz / "public" / "visual.js").read_text(encoding="utf-8")
        planos = (raiz / "public" / "planos-ui.js").read_text(encoding="utf-8")
        css = (raiz / "public" / "CSS.css").read_text(encoding="utf-8")
        self.assertIn('document.querySelector(".sugestoes")', visual)
        self.assertIn('document.querySelector(".kiara-quick-links")', visual)
        self.assertIn('atalhosOnboarding.forEach((elemento) => elemento.setAttribute("hidden", ""))', visual)
        self.assertIn("[hidden] { display: none !important; }", css)
        self.assertIn("data-abrir-plano-semanal", pagina)
        self.assertIn('class="sugestoes" hidden', pagina)
        self.assertIn('class="kiara-quick-links" aria-label="Acessos rápidos da Kiara" hidden', pagina)
        self.assertIn("const estado=await FitApp.api('/api/kiara/inicio')", planos)
        self.assertIn("sessao.configuracaoInicialPendente) return", planos)

    def test_perfil_completado_em_outra_tela_libera_questionario_antigo(self):
        aluno = {
            "id_aluno": 42, "nivel": "Iniciante", "objetivo": "Emagrecimento",
            "treinos_semana": 3, "data_nascimento": date(1995, 5, 12),
            "personalidade": "padrao",
        }
        with app.test_request_context("/api/chat"):
            session["avaliacao_inicial"] = servidor.avaliacao_inicial.criar_estado()
            with patch("servidor.buscar_aluno_por_id", return_value=aluno):
                retorno = servidor._responder_avaliacao_inicial({"id_aluno": 42}, "Quero um treino")
            self.assertIsNone(retorno)
            self.assertNotIn("avaliacao_inicial", session)

    def test_raiz_mantem_entrada_util_sem_redirecionar_para_tela_vazia(self):
        raiz = Path(__file__).resolve().parents[2]
        pagina = (raiz / "public" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('window.location.replace("/inicio")', pagina)
        self.assertNotIn('http-equiv="refresh"', pagina)
        self.assertIn("Entrar ou criar conta", pagina)
        self.assertIn('<a href="/inicio">Entrar ou criar conta</a>', pagina)

    def test_link_de_meus_treinos_tem_aparencia_de_botao(self):
        raiz = Path(__file__).resolve().parents[2]
        planos = (raiz / "public" / "planos-ui.js").read_text(encoding="utf-8")
        self.assertIn("criar('a','Abrir Meus treinos','fit-btn-outline-orange')", planos)

    def test_recursos_estaticos_usam_versao_para_invalidar_cache_antigo(self):
        raiz = Path(__file__).resolve().parents[2]
        paginas = [raiz / "private_pages" / "index.html"]
        paginas += list((raiz / "private_pages" / "pages").glob("*.html"))
        paginas += [raiz / "public" / "pages" / "conta.html"]
        for arquivo in paginas:
            texto = arquivo.read_text(encoding="utf-8")
            if ".js" in texto or ".css" in texto:
                self.assertIn("?v=2b9c654", texto, arquivo.name)

    @patch("servidor.DEMO_ONLINE", True)
    def test_arquivos_estaticos_da_demo_revalidam_cache(self):
        resposta = self.client.get("/visual.js?v=2b9c654")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            resposta.headers["Cache-Control"],
            "no-cache, max-age=0, must-revalidate",
        )


if __name__ == "__main__":
    unittest.main()
