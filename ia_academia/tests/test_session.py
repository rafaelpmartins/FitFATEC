import unittest
from unittest.mock import MagicMock, patch


from servidor import app


class TestSession(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("servidor.buscar_aluno_por_identificador")
    def test_login_cria_sessao(self, mock_buscar):
        mock_buscar.return_value = {
            "id_aluno": 1,
            "nome": "João Silva",
            "email": "joao@email.com",
            "senha_hash": "hash_qualquer",

        }
        with patch("servidor.verificar_senha", return_value=True), \
             patch("servidor.ultimo_id_mensagem", return_value=0):
            resp = self.client.post("/login", json={
                "email": "joao@email.com",
                "senha": "Senha123",
            })
        self.assertEqual(resp.status_code, 200)

        with self.client.session_transaction() as sess:
            self.assertIn("usuario", sess)
            self.assertEqual(sess["usuario"]["email"], "joao@email.com")

    @patch("servidor.buscar_aluno_por_identificador")
    def test_api_me_sem_sessao(self, mock_buscar):
        resp = self.client.get("/api/me")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.get_json()["erro"], "Não autenticado.")

    @patch("servidor.buscar_aluno_por_id")
    @patch("servidor.buscar_aluno_por_identificador")
    def test_api_me_com_sessao(self, mock_buscar, mock_buscar_id):
        mock_buscar.return_value = {
            "id_aluno": 1,
            "nome": "João Silva",
            "email": "joao@email.com",
            "senha_hash": "hash_qualquer",

        }
        mock_buscar_id.return_value = mock_buscar.return_value
        with patch("servidor.verificar_senha", return_value=True), \
             patch("servidor.ultimo_id_mensagem", return_value=0):
            self.client.post("/login", json={
                "email": "joao@email.com",
                "senha": "Senha123",
            })

        resp = self.client.get("/api/me")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["usuario"]["email"], "joao@email.com")
        self.assertNotIn("papel", data["usuario"])

    @patch("servidor.buscar_aluno_por_id", return_value=None)
    def test_sessao_de_usuario_excluido_e_encerrada(self, _):
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 5, "nome": "Conta excluída"}
        resp = self.client.get("/api/me")
        self.assertEqual(resp.status_code, 401)
        with self.client.session_transaction() as sess:
            self.assertNotIn("usuario", sess)

    @patch("servidor.buscar_aluno_por_identificador")
    def test_logout_limpa_sessao(self, mock_buscar):
        mock_buscar.return_value = {
            "id_aluno": 1,
            "nome": "João Silva",
            "email": "joao@email.com",
            "senha_hash": "hash_qualquer",

        }
        with patch("servidor.verificar_senha", return_value=True), \
             patch("servidor.ultimo_id_mensagem", return_value=0):
            self.client.post("/login", json={
                "email": "joao@email.com",
                "senha": "Senha123",
            })

        resp = self.client.post("/logout")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["mensagem"], "Logout realizado com sucesso.")

        resp = self.client.get("/api/me")
        self.assertEqual(resp.status_code, 401)

    def test_logout_sem_sessao(self):
        resp = self.client.post("/logout")
        self.assertEqual(resp.status_code, 200)

    @patch("servidor.verificar_senha", return_value=True)
    @patch("servidor.get_db_connection")
    def test_excluir_conta_remove_apenas_conta_autenticada_e_limpa_sessao(self, mock_db, _):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"senha_hash": "hash"}
        cursor.rowcount = 1
        conn = MagicMock()
        conn.cursor.return_value = cursor
        mock_db.return_value = conn
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 42, "nome": "Teste"}

        resp = self.client.delete("/api/conta", json={"senha": "senha correta"})

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(conn.commit.called)
        self.assertFalse(conn.rollback.called)
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("DELETE FROM aluno WHERE id_aluno = %s" in sql for sql in statements))
        self.assertTrue(all(call.args[1] == (42,) for call in cursor.execute.call_args_list))
        with self.client.session_transaction() as sess:
            self.assertNotIn("usuario", sess)

    @patch("servidor.verificar_senha", return_value=False)
    @patch("servidor.get_db_connection")
    def test_excluir_conta_com_senha_incorreta_nao_apaga_dados(self, mock_db, _):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"senha_hash": "hash"}
        conn = MagicMock()
        conn.cursor.return_value = cursor
        mock_db.return_value = conn
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 42, "nome": "Teste"}

        resp = self.client.delete("/api/conta", json={"senha": "errada"})

        self.assertEqual(resp.status_code, 403)
        self.assertFalse(conn.commit.called)
        self.assertTrue(conn.rollback.called)
        self.assertEqual(cursor.execute.call_count, 1)

    def test_pagina_privada_antiga_redireciona_para_rota_autenticada(self):
        aluno = {"id_aluno": 5, "nivel": "Iniciante", "objetivo": "Emagrecimento",
                 "treinos_semana": 3, "data_nascimento": "1995-05-12",
                 "personalidade": "padrao"}
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 5}
        with patch("servidor.buscar_aluno_por_id", return_value=aluno):
            resp = self.client.get("/pages/perfil.html", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Meu perfil", resp.data)

    def test_pagina_privada_antiga_exige_login(self):
        resp = self.client.get("/pages/perfil.html")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.headers["Location"], "/pages/conta.html")

    @patch("servidor.buscar_aluno_por_id", return_value={
        "id_aluno": 5, "nivel": None, "objetivo": None,
        "treinos_semana": None, "data_nascimento": None,
        "personalidade": None,
    })
    def test_links_do_menu_abrem_com_perfil_ainda_em_configuracao(self, _):
        with self.client.session_transaction() as sess:
            sess["usuario"] = {"id_aluno": 5}
        for pagina in ("treinos", "agendamentos", "perfil", "configuracoes"):
            with self.subTest(pagina=pagina):
                resp = self.client.get(f"/app-page/{pagina}")
                self.assertEqual(resp.status_code, 200)
                resp.close()


if __name__ == "__main__":
    unittest.main()
