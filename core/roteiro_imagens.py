#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
roteiro_imagens.py - Gerador de Roteiro de 8 a 10 Cenas para o Modo Imagens do @um.lapso.
- Consome o estoque de temas e aprende com data/insights_resumo.json (métricas reais IG + YT).
- Alterna paletas visuais de alto contraste para evitar capas escuras repetitivas na grade.
"""

import os
import re
import json
import logging
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from dotenv import load_dotenv

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT_DIR, ".env"), override=True)

logger = logging.getLogger("roteiro_imagens")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

from core.brain_gemini import (
    gerar_novo_tema_inedito,
    _get_client,
    _gerar_com_fallback,
)


class CenaRoteiro(BaseModel):
    id: int = Field(description="Número sequencial da cena (1 a 10)")
    texto_fala: str = Field(description="Fala narrada da cena (13 a 17 palavras) com pontuação final (. ? !)")
    prompt_imagem_en: str = Field(
        description="Prompt visual detalhado em inglês, 9:16 vertical, alto contraste e iluminação variada, sem texto"
    )


class RoteiroCenasUmlapso(BaseModel):
    tema: str = Field(description="Tema do episódio")
    titulo: str = Field(description="Título magnético e intrigante de alto CTR (máx 60 caracteres)")
    descricao: str = Field(description="Sinopse rápida em 1 a 2 linhas com chamada provocativa")
    legenda_seo: str = Field(description="Gancho de texto magnético + 3 a 5 hashtags cirúrgicas")
    cenas: list[CenaRoteiro] = Field(description="Lista obrigatória com 8 a 10 cenas cinematográficas")


def _carregar_insights_recentes() -> str:
    caminho = os.path.join(ROOT_DIR, "data", "insights_resumo.json")
    if not os.path.exists(caminho):
        return ""
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
        return (dados.get("texto_resumo") or "").strip()
    except Exception:
        return ""


def obter_tema(tema_custom: Optional[str] = None) -> str:
    """Obtém tema customizado ou consome o próximo inédito do estoque."""
    if tema_custom and tema_custom.strip():
        tema = tema_custom.strip()
        caminho_hist = os.path.join(ROOT_DIR, "historico_temas.txt")
        try:
            with open(caminho_hist, "a", encoding="utf-8") as f:
                f.write(tema + "\n")
        except Exception:
            pass
        return tema
    return gerar_novo_tema_inedito()


def sanitizar_texto_fala(texto: str, eh_ultima_cena: bool = False) -> str:
    s = (texto or "").strip()
    s = re.sub(r'["\r\n\t]+', ' ', s).strip()
    if not s:
        return (
            "A física do planeta entraria em colapso antes que você pudesse reagir."
            if not eh_ultima_cena
            else "Você ficaria na superfície ou tentaria se esconder nos abrigos subterrâneos?"
        )

    if s[-1] not in ('.', '?', '!'):
        s += "?" if eh_ultima_cena else "."
    return s


def gerar_roteiro_cenas(tema: str) -> Dict[str, Any]:
    """
    Gera de 8 a 10 cenas cinematográficas no estilo @um.lapso via Gemini.
    Usa insights reais de performance e varia a iluminação visual para alto CTR.
    """
    from google.genai import types

    client = _get_client()
    insights_txt = _carregar_insights_recentes()
    bloco_insights = (
        f"\nDADOS REAIS DE PERFORMANCE DO CANAL (replique o estilo dos vencedores e evite os fracos):\n{insights_txt}\n"
        if insights_txt else ""
    )

    system_prompt = f"""
Você é o roteirista sênior e estrategista de retenção do canal '@um.lapso' (Mundo Improvável / Catástrofes Físicas / Paradoxos Científicos no TikTok, Reels e YouTube Shorts).
Sua missão é criar um roteiro cinematográfico de ALTÍSSIMA RETENÇÃO E CTR contendo OBRIGATORIAMENTE entre 8 e 10 cenas curtas (~45s a 55s no total).
{bloco_insights}
REGRAS ESTRITAS DE RETENÇÃO E PSICOLOGIA DE FEED:

1. GANCHO DE CHOQUE NOS PRIMEIROS 3 SEGUNDOS (Cena 1):
   - PROIBIDO começar com clichês lentos: "Imagine que você...", "Você já parou para pensar...", "Neste vídeo...", "E se...", "Existe um lugar...".
   - A Cena 1 DEVE começar no meio da consequência física mais chocante, com um dado visceral, tempo limite ou evento visual imediato que paralisa a rolagem do feed.

2. LINGUAGEM CONCRETA E VISCERAL (ZERO POESIA ABSTRATA):
   - PROIBIDO usar devaneios vazios como "a essência do cosmo se transforma" ou "mistérios que desafiam a compreensão".
   - Use SEMPRE impactos físicos tangíveis: oceanos secando, crosta terrestre rachando, neve cobrindo cidades, metais derretendo, pressão atmosférica e sobrevivência humana.
   - Fale SEMPRE no singular direcionado ao espectador ("você sente", "você observa", "seu corpo").

3. ESTRUTURA DE ESCALADA / LINHA DO TEMPO (Cenas 2 a 8/9):
   - Conduza a narrativa como uma linha do tempo implacável de causa e efeito ("Nos primeiros segundos...", "Após 10 minutos...", "Ao cair da primeira noite...", "No terceiro dia...").

4. FINAL COM CTA POLARIZADOR + GANCHO DE LOOP (Última Cena):
   - Termine com uma pergunta curta de escolha binária que force debate nos comentários, conectando com o gancho da Cena 1.

5. EXTENSÃO E PONTUAÇÃO OBRIGATÓRIA:
   - Exatamente entre 8 e 10 cenas, cada uma com 13 a 17 palavras (total entre 120 e 150 palavras).
   - TODAS as falas DEVEM terminar com pontuação (. ? ou !).

6. DIREÇÃO VISUAL DE ALTO CTR (PROIBIDO DEIXAR TODAS AS CENAS ESCURAS):
   - Para evitar capas repetitivas e escuras no feed, a CENA 1 (que vira a thumbnail do Short) DEVE ter iluminação vibrante, alto contraste e sujeito focal claro/iluminado (ex.: luz solar dourada intensa, contraste extremo entre gelo brilhante e lava laranja, plano aberto diurno de megacidade ou oceano recuando sob céu claro).
   - Varie a atmosfera visual entre as cenas (alternando cenas diurnas hiper-realistas, planos aéreos em escala monumental, close-up macro detalhado e contrastes quentes/frios), nunca repetindo o mesmo cenário.
   - Sempre incluir: "9:16 vertical framing, hyper-realistic 8k photography, dramatic high contrast lighting, vivid colors, crisp details, no text, no letters, no watermark".

7. METADADOS E SEO:
   - 'titulo': Título magnético de alto CTR (máx 60 caracteres), direto e intrigante.
   - 'descricao': Sinopse rápida em 1 a 2 linhas com chamada provocativa.
   - 'legenda_seo': Gancho de texto magnético + 3 a 5 hashtags cirúrgicas (#umlapso #curiosidades #ciencia #universo).
"""

    logger.info(f"[*] Gerando roteiro de 8 a 10 cenas (~45-55s) via Gemini para: '{tema}'...")
    response = _gerar_com_fallback(
        client=client,
        contents=f"Crie um roteiro cinematográfico completo de 8 a 10 cenas para o tema: {tema}",
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_schema=RoteiroCenasUmlapso,
            temperature=0.75,
        ),
    )

    dados = RoteiroCenasUmlapso.model_validate_json(response.text).model_dump()

    cenas = dados.get("cenas", [])
    if len(cenas) > 10:
        cenas = cenas[:10]

    cenas_validadas = []
    total_palavras = 0
    total_cenas = len(cenas)

    for i, c in enumerate(cenas):
        c_id = i + 1
        eh_ultima = (i == total_cenas - 1)
        texto_limpo = sanitizar_texto_fala(c.get("texto_fala", ""), eh_ultima_cena=eh_ultima)
        prompt_en = (
            c.get("prompt_imagem_en", "").strip()
            or f"Hyper-realistic 8k dramatic daylight scene of {tema}, 9:16 vertical, vivid high contrast, no text"
        )
        if "no text" not in prompt_en.lower():
            prompt_en += ", no text, no letters, no watermark"

        total_palavras += len(texto_limpo.split())
        cenas_validadas.append({
            "id": c_id,
            "texto_fala": texto_limpo,
            "prompt_imagem_en": prompt_en,
        })

    dados["cenas"] = cenas_validadas
    dados["tema"] = tema
    dados["titulo"] = (dados.get("titulo") or tema)[:60]
    dados["descricao"] = (dados.get("descricao") or "").strip()
    dados["legenda_seo"] = (dados.get("legenda_seo") or "#umlapso #curiosidades #ciencia #universo").strip()

    logger.info(
        f"[+] Roteiro estruturado: {len(cenas_validadas)} cenas | {total_palavras} palavras | Título: \"{dados.get('titulo')}\""
    )
    return dados