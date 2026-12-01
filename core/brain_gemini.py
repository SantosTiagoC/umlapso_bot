import os
import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=True)

_DEFAULT_FALLBACK_CHAIN = "gemini-3.5-flash-lite,gemini-3.7-flash,gemini-3.1-flash-lite,gemini-3.8-flash"

MODELOS_FALLBACK = [
    m.strip()
    for m in (os.getenv("GEMINI_MODEL_FAST") or _DEFAULT_FALLBACK_CHAIN).split(",")
    if m.strip()
]
if not MODELOS_FALLBACK:
    MODELOS_FALLBACK = [m.strip() for m in _DEFAULT_FALLBACK_CHAIN.split(",")]

MODEL_FAST = MODELOS_FALLBACK[0]
TIMEOUT_POR_MODELO = int(os.getenv("GEMINI_TIMEOUT_SEGUNDOS", "45"))

_client = None


def _get_client():
    """Inicializa o cliente oficial google-genai sob demanda."""
    global _client
    if _client is not None:
        return _client

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada no arquivo .env.")

    try:
        from google import genai
    except ImportError as e:
        raise ImportError(
            "Biblioteca 'google-genai' não instalada. Execute: pip install google-genai pydantic"
        ) from e

    _client = genai.Client(api_key=api_key)
    return _client


def _gerar_com_fallback(client, contents, config, timeout_segundos: int = TIMEOUT_POR_MODELO):
    """
    Executa generate_content percorrendo MODELOS_FALLBACK com timeout rígido por modelo.
    Evita ficar preso no retry interno do SDK quando um modelo gratuito retorna 503/429.
    """
    ultimo_erro = None
    for modelo in MODELOS_FALLBACK:
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            print(f"  [*] Tentando modelo Gemini: {modelo} (timeout {timeout_segundos}s)...")
            future = executor.submit(
                client.models.generate_content,
                model=modelo,
                contents=contents,
                config=config,
            )
            return future.result(timeout=timeout_segundos)
        except FuturesTimeoutError:
            ultimo_erro = TimeoutError(f"Timeout de {timeout_segundos}s excedido no modelo {modelo}")
            print(f"  [!] Modelo {modelo} demorou mais de {timeout_segundos}s. Pulando para o próximo...")
            continue
        except Exception as e:
            ultimo_erro = e
            msg = str(e)
            erros_recuperaveis = (
                "503",
                "429",
                "404",
                "UNAVAILABLE",
                "RESOURCE_EXHAUSTED",
                "NOT_FOUND",
                "high demand",
            )
            if any(cod in msg for cod in erros_recuperaveis):
                print(f"  [!] Modelo {modelo} indisponível ({msg[:90]}...). Tentando próximo da fila...")
                continue
            raise
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    raise RuntimeError(f"Todos os modelos Gemini falharam ({MODELOS_FALLBACK}). Último erro: {ultimo_erro}")


# =============================================================================
# CARREGADOR DE SKILLS (.md)
# =============================================================================

def carregar_skill(nome: str, fallback: str = "") -> str:
    """Lê instruções de sistema a partir de skills/<nome>.md."""
    caminho = ROOT_DIR / "skills" / f"{nome}.md"
    if caminho.exists():
        return caminho.read_text(encoding="utf-8").strip()
    return fallback


# =============================================================================
# SCHEMAS ESTRUTURADOS (PYDANTIC)
# =============================================================================

class PautaUmlapso(BaseModel):
    titulo_youtube: str = Field(description="Título chamativo (máx 60 caracteres)")
    descricao: str = Field(description="Descrição curta com 3 hashtags relevantes")
    roteiro_tts: str = Field(description="Roteiro narrado em português. Frases curtas, sombrias e de impacto.")
    prompts_video: list[str] = Field(
        description="Lista com exatamente 3 prompts detalhados em inglês (estilo cinematic, dark, surrealism)"
    )


class MetadadosVideo(BaseModel):
    titulo: str = Field(description="Título chamativo (máx 60 caracteres)")
    descricao: str = Field(description="Descrição curta e engajadora com chamada para ação")
    hashtags: str = Field(description="3 a 5 hashtags separadas por espaço")
    tags: list[str] = Field(description="Lista de 6 a 10 tags de SEO")


class TemaInedito(BaseModel):
    tema: str = Field(description="Tema hipotético, cósmico ou misterioso no formato 'E se...?' (máx 14 palavras)")
    angulo_gancho: str = Field(description="Gancho visual/narrativo seco para os primeiros 3 segundos")


class AuditoriaECopyMulti(BaseModel):
    aprovado: bool = Field(
        description="False apenas se houver erro visual grave, vídeo travado ou áudio mudo/corrompido"
    )
    nota_retencao: int = Field(description="Nota de 1 a 10 para retenção nos primeiros 3 segundos")
    motivo_reprovacao: Optional[str] = Field(
        default=None, description="Motivo objetivo caso aprovado seja False"
    )
    # Instagram Reels
    titulo_instagram: str = Field(description="Título curto e intrigante para Instagram Reels (máx 55 chars)")
    descricao_instagram: str = Field(description="Reflexão envolvente focada em salvamentos e comentários")
    hashtags_instagram: str = Field(description="4 a 5 hashtags de nicho separadas por espaço")
    comentario_fixado_ig: str = Field(description="Pergunta provocativa para o primeiro comentário no Reels")
    # YouTube Shorts
    titulo_youtube: str = Field(description="Título magnético de alto CTR para YouTube Shorts (máx 65 chars)")
    descricao_youtube: str = Field(description="Descrição estruturada com gancho + sinopse + pergunta para comentários")
    tags_youtube: list[str] = Field(description="Lista de 8 a 12 tags otimizadas para busca no YouTube")
    # TikTok
    titulo_tiktok: str = Field(description="Headline direta com palavras-chave de busca no TikTok")
    descricao_tiktok: str = Field(description="Legenda curta estilo SEO TikTok (máx 180 chars)")
    hashtags_tiktok: str = Field(description="3 a 4 hashtags de descoberta do TikTok")


class AvaliacaoYouTube(BaseModel):
    nota_atual: int = Field(description="Nota de 1 a 10 para atratividade e CTR do título atual")
    precisa_otimizar: bool = Field(description="True se a nota for menor ou igual a 7")
    motivo_diagnostico: str = Field(description="1 a 2 frases explicando o potencial ou fraqueza do título")
    titulo_otimizado: str = Field(description="Novo título de alto impacto até 70 chars")
    descricao_otimizada: str = Field(description="Nova descrição completa, envolvente e estruturada")
    tags_otimizadas: list[str] = Field(description="Lista de 8 a 12 tags de busca otimizadas")


# =============================================================================
# 1. COMPATIBILIDADE COM PIPELINE VEO / PAUTA
# =============================================================================

def gerar_pauta_umlapso(tema: str) -> dict:
    """Gera roteiro, metadados e prompts de vídeo em formato JSON estruturado via Gemini."""
    from google.genai import types

    client = _get_client()
    skill = carregar_skill(
        "umlapso_persona",
        fallback="Atue como roteirista sênior de vídeos curtos de mistério cósmico e paradoxos.",
    )

    prompt = f"Crie um roteiro de 30 segundos com 3 cenas cinematográficas sobre: {tema}"
    print(f"[*] Contactando Gemini para criar a pauta: {tema}...")

    resp = _gerar_com_fallback(
        client=client,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=skill,
            response_mime_type="application/json",
            response_schema=PautaUmlapso,
            temperature=0.7,
        ),
    )
    dados = PautaUmlapso.model_validate_json(resp.text)
    return dados.model_dump()


def gerar_metadados_video(pauta: str) -> dict:
    """Gera título, descrição, hashtags e tags otimizados via Gemini."""
    from google.genai import types

    client = _get_client()
    skill = carregar_skill(
        "umlapso_persona",
        fallback="Aja como especialista em SEO e retenção para TikTok, Instagram Reels e YouTube Shorts.",
    )

    prompt = f"Baseado no roteiro abaixo, crie metadados virais sem clichês de IA:\n\n{pauta}"
    print("[*] Gerando metadados (SEO) via Gemini...")

    resp = _gerar_com_fallback(
        client=client,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=skill,
            response_mime_type="application/json",
            response_schema=MetadadosVideo,
            temperature=0.6,
        ),
    )
    dados = MetadadosVideo.model_validate_json(resp.text)
    print(f"  [+] Título gerado: {dados.titulo}")
    return dados.model_dump()


# =============================================================================
# 2. GERADOR DE TEMA COM BASE EM MÉTRICAS REAIS (LOOP FECHADO IG + YT)
# =============================================================================

def gerar_novo_tema_inedito(resumo_metricas: str = "") -> str:
    """
    Consome o próximo tema de estoque_temas.txt.
    Se o estoque estiver vazio, gera um tema inédito via Gemini usando a Skill e as métricas recentes.
    """
    from google.genai import types

    caminho_estoque = ROOT_DIR / "estoque_temas.txt"
    caminho_historico = ROOT_DIR / "historico_temas.txt"

    temas_historico = set()
    if caminho_historico.exists():
        temas_historico = {
            linha.strip()
            for linha in caminho_historico.read_text(encoding="utf-8").splitlines()
            if linha.strip()
        }

    # 1. Consome da fila manual se existir
    if caminho_estoque.exists():
        estoque = [
            linha.strip()
            for linha in caminho_estoque.read_text(encoding="utf-8").splitlines()
            if linha.strip()
        ]
        while estoque:
            candidato = estoque.pop(0)
            if candidato and candidato not in temas_historico:
                caminho_estoque.write_text(
                    "\n".join(estoque) + ("\n" if estoque else ""), encoding="utf-8"
                )
                with open(caminho_historico, "a", encoding="utf-8") as f:
                    f.write(candidato + "\n")
                print(f"[+] Tema consumido do estoque ({len(estoque)} restantes): {candidato}")
                return candidato

    # 2. Carrega resumo automático de métricas (Instagram + YouTube) se disponível
    if not resumo_metricas:
        caminho_resumo = ROOT_DIR / "data" / "insights_resumo.json"
        if caminho_resumo.exists():
            try:
                dados_resumo = json.loads(caminho_resumo.read_text(encoding="utf-8"))
                resumo_metricas = dados_resumo.get("texto_resumo", "")
            except Exception:
                resumo_metricas = ""

    print("[*] Estoque vazio. Gerando novo tema inédito via Gemini...")
    client = _get_client()
    skill = carregar_skill(
        "umlapso_persona",
        fallback="Você é diretor de criação do canal '@um.lapso', focado em mistérios cósmicos e cenários hipotéticos ('E se...?').",
    )

    bloco_metricas = (
        f"\nDADOS REAIS DE PERFORMANCE RECENTE DO CANAL (INSTAGRAM + YOUTUBE):\n{resumo_metricas}\n"
        if resumo_metricas
        else ""
    )

    prompt = f"""
    Sugira 1 tema inédito, cinematográfico e visualmente épico no formato hipotético, cósmico ou misterioso ("E se...?").
    {bloco_metricas}
    NUNCA repita ou faça variações óbvias destes temas já publicados:
    {json.dumps(list(temas_historico)[-40:], ensure_ascii=False)}
    """

    resp = _gerar_com_fallback(
        client=client,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=skill,
            response_mime_type="application/json",
            response_schema=TemaInedito,
            temperature=0.85,
        ),
    )
    dados = TemaInedito.model_validate_json(resp.text)
    novo_tema = dados.tema.strip() or "E se a gravidade da Terra diminuísse pela metade por 10 minutos?"

    with open(caminho_historico, "a", encoding="utf-8") as f:
        f.write(novo_tema + "\n")

    print(f"[+] Novo tema gerado via Gemini: {novo_tema} (Gancho sugerido: {dados.angulo_gancho})")
    return novo_tema


# =============================================================================
# 3. AUDITORIA MULTIMODAL DO .MP4 + COPY NATIVA (INSTAGRAM / YOUTUBE / TIKTOK)
# =============================================================================

def auditar_video_e_gerar_copy(caminho_video: str, tema: str) -> AuditoriaECopyMulti:
    """
    Faz upload do vídeo renderizado para a File API do Gemini, realiza auditoria técnica/retenção
    e devolve copys nativas e distintas para Instagram Reels, YouTube Shorts e TikTok.
    """
    from google.genai import types

    if not os.path.exists(caminho_video):
        raise FileNotFoundError(f"Vídeo não encontrado para auditoria: {caminho_video}")

    client = _get_client()
    skill = carregar_skill(
        "qa_video",
        fallback=(
            "Você é diretor de retenção e SEO para Instagram Reels, YouTube Shorts e TikTok. "
            "Avalie os primeiros 3 segundos e crie copys distintas e nativas para cada uma das 3 redes."
        ),
    )

    print("[*] Enviando vídeo para auditoria multimodal no Gemini...")
    video_file = client.files.upload(file=caminho_video)

    tentativas = 0
    while getattr(video_file.state, "name", "") == "PROCESSING" and tentativas < 60:
        time.sleep(2)
        video_file = client.files.get(name=video_file.name)
        tentativas += 1

    if getattr(video_file.state, "name", "") == "FAILED":
        raise RuntimeError("Falha no processamento do vídeo pela File API do Gemini.")

    prompt = f"""
    Tema do episódio (@um.lapso): {tema}
    Assista ao vídeo completo (áudio, ritmo de cenas e atmosfera visual) e entregue:
    1. Auditoria técnica (aprovado/reprovado) e nota de retenção (1 a 10).
    2. Copy nativa para Instagram Reels + pergunta para primeiro comentário fixado.
    3. Título de alto CTR, descrição estruturada e tags de busca para YouTube Shorts.
    4. Copy nativa para TikTok (SEO de busca).
    """

    try:
        resp = _gerar_com_fallback(
            client=client,
            contents=[video_file, prompt],
            config=types.GenerateContentConfig(
                system_instruction=skill,
                response_mime_type="application/json",
                response_schema=AuditoriaECopyMulti,
                temperature=0.6,
            ),
        )
        return AuditoriaECopyMulti.model_validate_json(resp.text)
    finally:
        try:
            client.files.delete(name=video_file.name)
        except Exception:
            pass


# =============================================================================
# 4. OTIMIZADOR DE VÍDEOS DO YOUTUBE (CTR + SEO)
# =============================================================================

def avaliar_otimizacao_youtube(
    titulo_atual: str,
    descricao_atual: str,
    eh_short: bool,
    visualizacoes: int = 0,
    capitulos_existentes: str = "",
) -> dict:
    """Avalia título/descrição de um vídeo do YouTube e reescreve para alto CTR via Gemini."""
    from google.genai import types

    client = _get_client()
    skill = carregar_skill(
        "umlapso_persona",
        fallback="Você é estrategista chefe de audiência e CTR do YouTube do canal '@um.lapso'.",
    )

    prompt = f"""
    Analise este vídeo do canal '@um.lapso':
    - TÍTULO ATUAL: "{titulo_atual}"
    - DESCRIÇÃO ATUAL:
    \"\"\"
    {descricao_atual[:1200]}
    \"\"\"
    - TIPO: {"YouTube Shorts (Vertical)" if eh_short else "Vídeo Padrão / Documentário Horizontal (16:9)"}
    - VISUALIZAÇÕES ATUAIS: {visualizacoes}

    Regras:
    1. Dê uma nota de 1 a 10 para o título atual. Se <= 7, reescreva para alto CTR (até 70 chars), sem clickbait mentiroso.
    2. Se for Shorts, mantenha #Shorts no final do título. Se for vídeo longo horizontal, NUNCA use #Shorts.
    3. Reescreva a descrição com gancho forte, sinopse rápida, pergunta polarizadora e 4 a 6 hashtags no final.
    4. Sugira 8 a 12 tags de busca otimizadas.
    """

    resp = _gerar_com_fallback(
        client=client,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=skill,
            response_mime_type="application/json",
            response_schema=AvaliacaoYouTube,
            temperature=0.7,
        ),
    )
    dados = AvaliacaoYouTube.model_validate_json(resp.text).model_dump()
    if capitulos_existentes and capitulos_existentes not in dados["descricao_otimizada"]:
        dados["descricao_otimizada"] = dados["descricao_otimizada"].strip() + "\n\n" + capitulos_existentes
    return dados


# =============================================================================
# 5. HELPER DE LEGENDA CURTA PARA STORIES (REPOST ENGINE)
# =============================================================================

def gerar_legenda_story_gemini(caption_original: str, prompt_customizado: str = "") -> str:
    """Gera chamada curta para Story usando Gemini + Skill umlapso_persona."""
    from google.genai import types

    client = _get_client()
    skill = carregar_skill("umlapso_persona", fallback="")
    ctx = caption_original[:400] if caption_original else "(sem legenda original)"

    if prompt_customizado:
        prompt = prompt_customizado.format(caption_original=ctx, formato="Story")
    else:
        prompt = (
            f"Crie uma chamada curta e enigmática (1 a 2 frases) para Story convidando a assistir o vídeo completo no feed.\n"
            f"Contexto do post: {ctx}\n"
            f"Responda apenas com o texto pronto, sem aspas."
        )

    resp = _gerar_com_fallback(
        client=client,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=skill if skill else None,
            temperature=0.7,
            max_output_tokens=120,
        ),
    )
    return (resp.text or "").strip().strip('"').strip("'")