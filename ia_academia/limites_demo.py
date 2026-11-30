"""Contadores compartilhados por instâncias da hospedagem, em janelas UTC fixas."""
import os
import time


def limite_env(nome, padrao):
    try:
        return max(0, int(os.getenv(nome, str(padrao))))
    except ValueError:
        return padrao


def reservar_limites(conectar, regras, agora=None):
    """Reserva todos os limites ou nenhum, atomicamente. Erros não liberam consumo."""
    agora = int(time.time() if agora is None else agora)
    if any(limite <= 0 for _, _, limite in regras):
        return False
    conn = conectar()
    try:
        cur = conn.cursor()
        try:
            # Ordem estável evita inversão de locks entre requisições concorrentes.
            for chave, janela, limite in sorted(regras):
                inicio = agora // janela * janela
                cur.execute("INSERT INTO demo_cota (chave, inicio, usos) VALUES (%s,%s,0) "
                            "ON DUPLICATE KEY UPDATE usos=usos", (chave, inicio))
                cur.execute("SELECT usos FROM demo_cota WHERE chave=%s AND inicio=%s FOR UPDATE", (chave, inicio))
                if cur.fetchone()[0] >= limite:
                    conn.rollback()
                    return False
                cur.execute("UPDATE demo_cota SET usos=usos+1 WHERE chave=%s AND inicio=%s", (chave, inicio))
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        conn.close()
