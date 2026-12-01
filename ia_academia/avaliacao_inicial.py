"""Configuração inicial guiada da Kiara.

As escolhas ficam na sessão até o aluno revisar e confirmar. O backend
valida os valores e grava tudo de uma vez; a IA não escreve no banco.
"""
from datetime import date, datetime
import re
import unicodedata

from treinos.regras import normalizar_nivel, normalizar_objetivo, prescricao
import personalidades

ETAPAS = ('experiencia', 'objetivo', 'frequencia', 'duracao', 'nascimento', 'personalidade')
VERSAO_ESTADO = 2
ESCOLHAS = {
    'experiencia': [
        ('Estou começando', 'Iniciante'),
        ('Estou voltando a treinar', 'Iniciante'),
        ('Treino de vez em quando', 'Iniciante'),
        ('Treino regularmente', 'Intermediário'),
        ('Tenho bastante experiência', 'Avançado'),
    ],
    'objetivo': [
        ('Ganhar massa muscular', 'Ganhar massa muscular'),
        ('Emagrecer', 'Emagrecimento'),
        ('Melhorar condicionamento', 'Condicionamento físico'),
        ('Saúde e bem-estar', 'Saúde e bem-estar'),
    ],
    'frequencia': [(f'{n} {"dia" if n == 1 else "dias"} por semana', n) for n in range(1, 8)],
    'duracao': [('Até 30 minutos', 30), ('45 minutos', 45), ('60 minutos', 60), ('Prefiro decidir a cada treino', None)],
    'personalidade': [(item['nome'], codigo) for codigo, item in personalidades.PERSONALIDADES.items()],
}
CAMPOS = {
    'experiencia': 'nivel', 'objetivo': 'objetivo', 'frequencia': 'treinos_semana',
    'duracao': 'minutos_por_sessao', 'nascimento': 'data_nascimento',
    'personalidade': 'personalidade',
}
PERGUNTAS = {
    'experiencia': 'Antes de montar seu treino, qual opção descreve melhor sua experiência? Você também pode responder com suas palavras.',
    'objetivo': 'Qual é seu principal objetivo atualmente?',
    'frequencia': 'Quantos dias por semana você pretende treinar?',
    'duracao': 'Quanto tempo você costuma ter para cada treino? Isso ajuda a montar fichas que caibam na sua rotina.',
    'personalidade': 'Escolha o jeito que prefere que eu converse com você. Isso muda meu tom, não a segurança ou os exercícios.',
    'nascimento': 'Qual é sua data de nascimento? Essa informação é obrigatória para concluir seu perfil. Use o campo de data acima.',
}


def _norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s or '').lower())
                   if not unicodedata.combining(c)).strip()


def precisa_configurar(aluno):
    campos_obrigatorios = ('nivel', 'objetivo', 'treinos_semana', 'data_nascimento', 'personalidade')
    return any(not aluno.get(campo) for campo in campos_obrigatorios)


def criar_estado(_aluno=None):
    """Sempre inicia a sequência completa; nenhum valor do perfil pula uma pergunta."""
    dados = {campo: None for campo in (
        'nivel', 'objetivo', 'treinos_semana', 'minutos_por_sessao',
        'data_nascimento', 'personalidade',
    )}
    return {
        'versao': VERSAO_ESTADO,
        'etapa': ETAPAS[0],
        'pendentes': list(ETAPAS),
        'respondidas': [],
        'dados': dados,
        'editando': False,
    }


def atualizar_estado(estado, aluno):
    """Descarta estados da versão anterior, que permitiam confirmar sem todos os dados."""
    if (not isinstance(estado, dict)
            or estado.get('versao') != VERSAO_ESTADO
            or not isinstance(estado.get('dados'), dict)
            or estado.get('etapa') not in (*ETAPAS, 'confirmacao')
            or not isinstance(estado.get('respondidas'), list)
            or not isinstance(estado.get('pendentes'), list)):
        return criar_estado(aluno)
    return estado


def pronto_para_salvar(estado):
    """Valida servidor-side que todas as perguntas e campos obrigatórios foram concluídos."""
    if not isinstance(estado, dict) or estado.get('etapa') != 'confirmacao':
        return False
    if set(estado.get('respondidas') or ()) != set(ETAPAS):
        return False
    dados = estado.get('dados') or {}
    return all(dados.get(campo) not in (None, '') for campo in (
        'nivel', 'objetivo', 'treinos_semana', 'data_nascimento', 'personalidade',
    ))


def pergunta(estado):
    return resumo(estado['dados']) if estado['etapa'] == 'confirmacao' else PERGUNTAS[estado['etapa']]


def opcoes(estado, idade=None):
    etapa = estado['etapa']
    if etapa == 'confirmacao':
        escolhas = (
            'Confirmar e salvar', 'Alterar experiência', 'Alterar objetivo',
            'Alterar frequência', 'Alterar duração', 'Alterar data de nascimento',
            'Alterar personalidade')
        return [{'rotulo': r, 'valor': r} for r in escolhas]
    if etapa == 'nascimento':
        return []
    return [{'rotulo': nome, 'valor': nome} for nome, _ in ESCOLHAS.get(etapa, [])]


def _experiencia(texto):
    if any(s in texto for s in ('ocasional', 'vez em quando', 'as vezes', 'irregular', 'pouco', 'comec', 'iniciante', 'nunca', 'voltando', 'retom', 'voltei', 'parad')):
        return 'Iniciante'
    if 'avancad' in texto or 'bastante experiencia' in texto:
        return 'Avançado'
    if 'regularmente' in texto or 'intermediari' in texto or 'ha 1 ano' in texto or 'ha um ano' in texto:
        return 'Intermediário'
    return None


def _objetivo(texto):
    for palavra, campo in [('massa','Ganhar massa muscular'), ('musculo','Ganhar massa muscular'), ('hipertrof','Ganhar massa muscular'),
                          ('emagrec','Emagrecimento'), ('perder peso','Emagrecimento'), ('condicionamento','Condicionamento físico'),
                          ('resistencia','Condicionamento físico'), ('saude','Saúde e bem-estar'), ('bem-estar','Saúde e bem-estar')]:
        if palavra in texto: return campo
    return None


def _frequencia(texto):
    match = re.search(r'\b([1-7])\b', texto)
    if match: return int(match.group(1))
    for palavra, n in (('um',1), ('uma',1), ('dois',2), ('duas',2), ('tres',3), ('quatro',4), ('cinco',5), ('seis',6), ('sete',7)):
        if re.search(r'\b'+palavra+r'\b', texto): return n
    return None


def _duracao(texto):
    if any(s in texto for s in ('decidir', 'cada treino', 'variavel', 'sem preferencia')):
        return None, True
    if 'curto' in texto or 'rapid' in texto: return 30, True
    if 'medio' in texto or 'moderado' in texto: return 45, True
    match = re.search(r'\b(30|45|60)\b', texto)
    return (int(match.group(1)), True) if match else (None, False)


def _nascimento(texto):
    valor = texto.strip()
    try:
        if re.fullmatch(r'\d{2}/\d{2}/\d{4}', valor):
            return datetime.strptime(valor, '%d/%m/%Y').date()
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', valor):
            return date.fromisoformat(valor)
    except ValueError:
        pass
    return None


def resumo(dados):
    nivel = dados.get('nivel')
    objetivo = dados.get('objetivo')
    freq = dados.get('treinos_semana')
    tempo = dados.get('minutos_por_sessao')
    nascimento = dados.get('data_nascimento') or 'Não informado'
    persona = personalidades.PERSONALIDADES.get(dados.get('personalidade') or 'padrao', personalidades.PERSONALIDADES['padrao'])['nome']
    parametros = prescricao(normalizar_objetivo(objetivo), normalizar_nivel(nivel))
    duracao = f'{tempo} min' if tempo else 'Definida a cada treino'
    return (f'Vamos conferir seu perfil antes de salvar:\n'
            f'• Nível inicial sugerido: {nivel}\n'
            f'• Objetivo: {objetivo}\n'
            f'• Frequência: {freq} dia(s) por semana\n'
            f'• Duração: {duracao}\n'
            f'• Data de nascimento: {nascimento}\n'
            f'• Personalidade: {persona}\n\n'
            f'Como referência, o gerador considera {parametros["series"]} séries, '
            f'{parametros["repeticoes"]} repetições e {parametros["intervalo_seg"]}s de descanso '
            'para exercícios principais. É uma sugestão inicial, não uma avaliação física. '
            'Confirma ou quer alterar alguma opção?')


def _proxima(estado):
    pendentes = estado['pendentes']
    etapa = estado['etapa']
    if etapa not in estado['respondidas']:
        estado['respondidas'].append(etapa)
    if etapa in pendentes:
        pendentes.remove(etapa)
    if estado.get('editando'):
        estado['etapa'] = 'confirmacao'
        estado['editando'] = False
        return pergunta(estado)
    estado['etapa'] = pendentes[0] if pendentes else 'confirmacao'
    return pergunta(estado)


def responder(estado, mensagem):
    """Retorna resposta, ação e estado; só a ação confirmar autoriza persistência."""
    texto = _norm(mensagem)
    etapa = estado['etapa']
    dados = estado['dados']
    if etapa == 'confirmacao':
        if texto in ('confirmar', 'confirmar e salvar', 'sim', 'pode salvar', 'salvar', 'confirmo'):
            if not pronto_para_salvar(estado):
                etapa_faltante = next((item for item in ETAPAS if item not in estado.get('respondidas', [])), None)
                if etapa_faltante:
                    estado['etapa'] = etapa_faltante
                    return pergunta(estado), 'continuar', estado
                return 'Revise o perfil e responda todas as perguntas obrigatórias antes de salvar.', 'continuar', estado
            return 'Configuração confirmada.', 'confirmar', estado
        for campo, destino in (('experiencia','experiencia'), ('objetivo','objetivo'),
                               ('frequencia','frequencia'), ('duracao','duracao'),
                               ('data de nascimento','nascimento'), ('personalidade','personalidade')):
            if texto == f'alterar {campo}':
                estado['etapa'] = destino
                estado['editando'] = True
                return pergunta(estado), 'continuar', estado
        return 'Você pode confirmar ou clicar em uma opção para alterar.', 'continuar', estado
    if etapa == 'nascimento':
        nascimento = _nascimento(mensagem)
        if not nascimento:
            return 'A data de nascimento é obrigatória. Informe DD/MM/AAAA ou use o campo de data.', 'continuar', estado
        idade_informada = personalidades.calcular_idade(nascimento)
        if idade_informada is None or idade_informada < 0 or idade_informada > 120:
            return 'Essa data não parece válida. Confira e tente novamente.', 'continuar', estado
        dados['data_nascimento'] = nascimento.isoformat()
        if (dados.get('personalidade') == 'ofensiva' and idade_informada < 18):
            dados['personalidade'] = None
            estado['etapa'] = 'personalidade'
            estado['editando'] = False
            return 'Sem filtro é exclusivo para maiores de 18 anos. Escolha outra personalidade.', 'continuar', estado
        return _proxima(estado), 'continuar', estado

    valor = None
    encontrado = False
    for rotulo, v in ESCOLHAS[etapa]:
        if texto == _norm(rotulo):
            valor, encontrado = v, True
            break
    if not encontrado:
        if etapa == 'experiencia': valor = _experiencia(texto)
        elif etapa == 'objetivo': valor = _objetivo(texto)
        elif etapa == 'frequencia': valor = _frequencia(texto)
        elif etapa == 'duracao': valor, encontrado = _duracao(texto)
        elif etapa == 'personalidade':
            for codigo, item in personalidades.PERSONALIDADES.items():
                if texto in (_norm(codigo), _norm(item['nome'])):
                    valor = codigo
                    break
    if valor is None and not encontrado:
        # Cumprimentos, dúvidas e respostas vagas não viram mensagens de erro repetitivas.
        if any(s in texto for s in ('ola', 'oi', 'tudo bem', 'bom dia', 'boa tarde', 'boa noite')):
            return 'Oi! Tudo bem por aqui 😊 ' + pergunta(estado), 'continuar', estado
        return 'Você pode selecionar uma das opções abaixo ou responder com suas palavras. ' + pergunta(estado), 'continuar', estado
    if etapa == 'personalidade' and valor == 'ofensiva':
        idade_valida = personalidades.calcular_idade(dados.get('data_nascimento'))
        if idade_valida is None or idade_valida < 18:
            return 'Sem filtro é apenas para maiores de 18 anos. Escolha outra personalidade.', 'continuar', estado
    dados[CAMPOS[etapa]] = valor
    return _proxima(estado), 'continuar', estado
