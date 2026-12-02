#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
roteiro_longo.py - Gerador de Roteiro Documental 16:9 (3 a 5 minutos) para @um.lapso no YouTube.
- Integra data/insights_resumo.json para priorizar temas de alto CTR/views.
- Gera prompts 16:9 com variedade luminosa e contraste alto (evita capas todas pretas).
- Gera 'texto_capa_thumb' (2 a 4 palavras) para estampar na thumbnail 1280x720.
"""

import os
import re
import json
import logging
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
from openai import OpenAI

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT_DIR, ".env"), override=True)

logger = logging.getLogger("roteiro_longo")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

CAMINHO_HISTORICO_LONGOS = os.path.join(ROOT_DIR, "data", "historico_temas_longos.txt")
CAMINHO_ESTOQUE = os.path.join(ROOT_DIR, "estoque_temas.txt")
CAMINHO_INSIGHTS = os.path.join(ROOT_DIR, "data", "insights_resumo.json")


def _carregar_insights_resumo() -> str:
    if not os.path.exists(CAMINHO_INSIGHTS):
        return ""
    try:
        with open(CAMINHO_INSIGHTS, "r", encoding="utf-8") as f:
            return (json.load(f).get("texto_resumo") or "").strip()
    except Exception:
        return ""


def obter_tema_longo(tema_custom: Optional[str] = None) -> str:
    """
    Obtém tema customizado ou seleciona o próximo tema inédito para vídeo longo,
    registrando exclusivamente em data/historico_temas_longos.txt sem alterar estoque_temas.txt.
    """
    os.makedirs(os.path.dirname(CAMINHO_HISTORICO_LONGOS), exist_ok=True)

    temas_usados = set()
    if os.path.exists(CAMINHO_HISTORICO_LONGOS):
        try:
            with open(CAMINHO_HISTORICO_LONGOS, "r", encoding="utf-8") as f:
                temas_usados = {linha.strip() for linha in f if linha.strip()}
        except Exception:
            pass

    if tema_custom and tema_custom.strip():
        tema = tema_custom.strip()
        if tema not in temas_usados:
            try:
                with open(CAMINHO_HISTORICO_LONGOS, "a", encoding="utf-8") as f:
                    f.write(tema + "\n")
            except Exception:
                pass
        return tema

    if os.path.exists(CAMINHO_ESTOQUE):
        try:
            with open(CAMINHO_ESTOQUE, "r", encoding="utf-8") as f:
                candidatos = [linha.strip() for linha in f if linha.strip()]
            for c in candidatos:
                if c not in temas_usados:
                    with open(CAMINHO_HISTORICO_LONGOS, "a", encoding="utf-8") as f:
                        f.write(c + "\n")
                    logger.info(f"[+] Tema selecionado do estoque para vídeo longo: {c}")
                    return c
        except Exception as e:
            logger.warning(f"[!] Erro ao ler estoque de temas: {e}")

    logger.info("[*] Gerando novo tema documental longo inédito via OpenAI...")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "E se todos os oceanos da Terra secassem em 24 horas?"

    insights = _carregar_insights_resumo()
    client = OpenAI(api_key=api_key)
    prompt_tema = f"""
    Atue como diretor de criação do canal @um.lapso (Catástrofes Físicas / Ciência Extrema / Cenários "E se...").
    Gere 1 tema épico e visualmente chocante para documentário de 4 a 5 minutos no YouTube.
    Priorize cenários planetários tangíveis (oceanos, sol, gelo, gravidade, atmosfera, megacidades) que tiveram melhor desempenho:
    {insights}

    Temas já usados recentemente (NÃO repetir):
    {json.dumps(list(temas_usados)[-30:], ensure_ascii=False)}

    Retorne apenas JSON: {{"tema": "E se... (frase instigante)"}}
    """
    try:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt_tema}],
            temperature=0.85,
        )
        dados = json.loads(res.choices[0].message.content)
        novo_tema = dados.get("tema", "").strip() or "E se o núcleo da Terra começasse a esfriar abruptamente?"
        with open(CAMINHO_HISTORICO_LONGOS, "a", encoding="utf-8") as f:
            f.write(novo_tema + "\n")
        return novo_tema
    except Exception as e:
        logger.warning(f"[!] Erro ao gerar tema dinâmico: {e}")
        return "E se a velocidade da luz diminuísse para 100 quilômetros por hora?"


def sanitizar_fala_pt(texto: str, eh_ultima: bool = False) -> str:
    s = (texto or "").strip()
    s = re.sub(r'["\r\n\t]+', ' ', s).strip()
    if not s:
        return (
            "As consequências físicas dessa ruptura alterariam irreversivelmente a estrutura da realidade ao seu redor."
            if not eh_ultima
            else "Se você estivesse diante dessa escolha irreversível, qual decisão tomaria nos comentários?"
        )
    if s[-1] not in ('.', '?', '!'):
        s += "?" if eh_ultima else "."
    return s


def expandir_cenas_curtas(client: OpenAI, capitulos_raw: List[Dict[str, Any]], tema: str) -> List[Dict[str, Any]]:
    prompt_exp = f"""
    Você é o diretor narrativo e estrategista de retenção de documentários científicos de @um.lapso.
    O roteiro gerado sobre o tema '{tema}' possui cenas com falas muito curtas.
    REESCREVA e EXPANDA o texto 'fala_pt' de CADA cena para conter OBRIGATORIAMENTE entre 20 e 28 palavras em português.

    DIRETRIZES:
    - Fale sempre no singular direto ('você'), fundamentado em consequências físicas, biológicas e estruturais concretas.
    - Cena 1: Gancho de choque imediato, sem introduções lentas.
    - Cenas finais dos Capítulos 1 a 4: Micro-gancho (open loop) antecipando o próximo capítulo.
    - Cena final do Capítulo 5: Dilema polarizador para debate nos comentários.
    - Cada cena deve terminar com pontuação completa (. ? !).
    - Mantenha EXATAMENTE os mesmos capítulos, quantidade de cenas, IDs e 'prompt_imagem_en'.

    Roteiro atual:
    {json.dumps(capitulos_raw, ensure_ascii=False)}

    Retorne EXCLUSIVAMENTE: {{"capitulos": [...]}}
    """
    try:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt_exp}],
            temperature=0.7,
        )
        dados_exp = json.loads(res.choices[0].message.content)
        caps = dados_exp.get("capitulos", [])
        if caps and isinstance(caps, list) and len(caps) == len(capitulos_raw):
            logger.info("[+] Cenas expandidas com sucesso pela OpenAI para atingir duração ideal.")
            return caps
    except Exception as e:
        logger.warning(f"[!] Falha na expansão de cenas: {e}")
    return capitulos_raw


def gerar_roteiro_longo(tema: str) -> Dict[str, Any]:
    """
    Gera roteiro documental de 3 a 5 minutos (450 a 720 palavras, 4 a 5 capítulos, 22 a 32 cenas)
    com direção de arte de alto contraste para thumbnail e cenas.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY ausente no arquivo .env.")

    client = OpenAI(api_key=api_key)
    insights = _carregar_insights_resumo()
    bloco_insights = f"\nMÉTRICAS REAIS DO CANAL:\n{insights}\n" if insights else ""

    system_prompt = f"""
Você é o roteirista-chefe e estrategista de retenção do canal '@um.lapso', especializado em documentários cinematográficos de ciência extrema, catástrofes planetárias e cenários "E se..." no YouTube.
{bloco_insights}
REGRAS DE RETENÇÃO DOCUMENTAL E CTR:

1. GANCHO CRÍTICO NOS PRIMEIROS 15 SEGUNDOS (Capítulo 1 / Cena 1):
   - PROIBIDO começar com introduções lentas ("Imagine que você...", "O universo é repleto de mistérios...", "Hoje vamos descobrir...", "E se...").
   - Abra DIRETAMENTE no momento físico mais chocante e visual do cenário.

2. LINGUAGEM CONCRETA E CONSEQUÊNCIAS REAIS:
   - Fuja de poesia abstrata. Ancore em pressão atmosférica, oceanos, temperatura, colapso de estruturas, clima e comportamento humano.
   - Fale SEMPRE no singular ("você", "seus olhos", "ao seu redor").

3. RETENÇÃO ENTRE CAPÍTULOS (OPEN LOOPS NOS CAPÍTULOS 1 A 4):
   - A última cena dos Capítulos 1, 2, 3 e 4 DEVE conter um micro-gancho antecipando o próximo desdobramento.

4. DILEMA FINAL POLARIZADOR (Capítulo 5 / Última Cena):
   - Feche com uma escolha binária marcante para gerar comentários.

5. ESTRUTURA E EXTENSÃO OBRIGATÓRIA:
   - Entre 500 e 720 palavras narradas no total (20 a 28 palavras por cena, 4 a 5 capítulos, 22 a 28 cenas).
   - TODAS as falas devem terminar com pontuação completa (. ? ou !).

6. DIREÇÃO VISUAL WIDESCREEN 16:9 (ALTO CONTRASTE — NÃO FAZER TUDO ESCURO):
   - Varie a iluminação ao longo dos capítulos: use luz solar dramática, contraste quente/frio (fogo/gelo, dourado/azul), planos aéreos diurnos de cidades/oceanos, e cenas noturnas apenas quando fizer sentido narrativo.
   - Obrigatório incluir em cada cena: "widescreen 16:9 horizontal composition, hyper-realistic 8k cinema, high contrast vivid lighting, crisp details, no text, no watermark, no border".
   - 'prompt_thumbnail_en': Cena de capa ULTRA IMPACTANTE e LUMINOSA/CONTRASTADA (ex.: sujeito ou planeta em destaque com iluminação dourada/vermelha forte contra fundo azul profundo, altíssimo contraste para tela pequena de celular), sem texto embutido na geração, widescreen 16:9.
   - 'texto_capa_thumb': Texto curto de 2 a 4 palavras em CAIXA ALTA para ser estampado na thumbnail (ex.: "SEM OCEANOS", "O FIM DA TERRA", "72 HORAS RESTANTES").

7. METADADOS YOUTUBE:
   - 'titulo': Título magnético de alto CTR até 72 caracteres, SEM #Shorts.
   - 'descricao_base': Sinopse cativante em 2 parágrafos.
   - 'tags': 8 a 12 tags de busca no YouTube.

Retorne EXCLUSIVAMENTE JSON válido:
{{
  "tema": "<tema>",
  "titulo": "<titulo_ate_72_chars>",
  "texto_capa_thumb": "<2_A_4_PALAVRAS>",
  "descricao_base": "<sinopse_e_chamada>",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8"],
  "prompt_thumbnail_en": "widescreen 16:9 cinematic thumbnail, ultra detailed, vivid high contrast lighting, dramatic focal subject, no text, no letters, no watermark",
  "capitulos": [
    {{
      "nome_capitulo": "1. O Ponto de Ruptura",
      "cenas": [
        {{
          "id": 1,
          "fala_pt": "Texto da cena 1.",
          "prompt_imagem_en": "widescreen 16:9 horizontal composition..."
        }}
      ]
    }}
  ]
}}
"""

    logger.info(f"[*] Gerando roteiro documental longo para o tema: '{tema}'...")
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Desenvolva o documentário cinematográfico completo sobre: {tema}"},
        ],
        temperature=0.75,
    )

    conteudo = response.choices[0].message.content
    try:
        dados = json.loads(conteudo)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Erro ao decodificar JSON do roteiro longo: {e}\nResposta crua: {conteudo}")

    capitulos_raw = dados.get("capitulos", [])
    if not capitulos_raw:
        raise ValueError("Roteiro gerado não contém lista de capítulos.")

    palavras_iniciais = sum(
        len(c.get("fala_pt", "").split())
        for cap in capitulos_raw
        for c in cap.get("cenas", [])
    )
    if palavras_iniciais < 440:
        logger.info(f"[*] Roteiro com {palavras_iniciais} palavras (abaixo de 440). Expandindo cenas...")
        capitulos_raw = expandir_cenas_curtas(client, capitulos_raw, tema)

    cenas_planas = []
    capitulos_normalizados = []
    contador_cena = 1
    total_cenas_estimado = sum(len(c.get("cenas", [])) for c in capitulos_raw)
    palavras_totais = 0

    for cap_idx, cap in enumerate(capitulos_raw):
        nome_cap = cap.get("nome_capitulo", f"Capítulo {cap_idx + 1}").strip()
        cenas_cap = []
        for c in cap.get("cenas", []):
            eh_ultima = (contador_cena == total_cenas_estimado)
            texto_fala = sanitizar_fala_pt(c.get("fala_pt", ""), eh_ultima=eh_ultima)
            palavras_totais += len(texto_fala.split())

            prompt_en = c.get("prompt_imagem_en", "").strip()
            if "16:9" not in prompt_en:
                prompt_en = f"widescreen 16:9 horizontal composition, {prompt_en}, high contrast, no text, no watermark"

            cena_obj = {
                "id": contador_cena,
                "capitulo": nome_cap,
                "capitulo_idx": cap_idx,
                "fala_pt": texto_fala,
                "prompt_imagem_en": prompt_en,
            }
            cenas_cap.append(cena_obj)
            cenas_planas.append(cena_obj)
            contador_cena += 1

        capitulos_normalizados.append({
            "nome_capitulo": nome_cap,
            "cenas": cenas_cap,
        })

    titulo = dados.get("titulo", tema).replace("#Shorts", "").replace("#shorts", "").strip()
    descricao_base = dados.get("descricao_base", "").replace("#Shorts", "").replace("#shorts", "").strip()
    texto_capa = (dados.get("texto_capa_thumb") or "").strip().upper()
    if not texto_capa:
        palavras_t = [p for p in re.sub(r"[^\w\s]", "", titulo).split() if len(p) > 2]
        texto_capa = " ".join(palavras_t[:3]).upper() or "O QUE ACONTECERIA?"

    prompt_thumb = dados.get("prompt_thumbnail_en", "").strip()
    if not prompt_thumb or "16:9" not in prompt_thumb:
        prompt_thumb = (
            f"widescreen 16:9 cinematic thumbnail, ultra detailed, vivid high contrast lighting, "
            f"dramatic visual of {tema}, bright highlights and deep shadows, no text, no letters, no watermark"
        )

    resultado = {
        "tema": tema,
        "titulo": titulo[:75],
        "texto_capa_thumb": texto_capa[:28],
        "descricao_base": descricao_base,
        "tags": dados.get("tags", ["umlapso", "misterio", "ciencia", "universo", "documentario"]),
        "prompt_thumbnail_en": prompt_thumb,
        "capitulos": capitulos_normalizados,
        "cenas_planas": cenas_planas,
        "total_cenas": len(cenas_planas),
        "total_palavras": palavras_totais,
    }

    logger.info(
        f"[+] Roteiro longo concluído: {len(capitulos_normalizados)} caps | {len(cenas_planas)} cenas | "
        f"{palavras_totais} palavras | Capa: '{resultado['texto_capa_thumb']}'"
    )
    return resultado