import os
import json
import requests
import logging
from datetime import datetime
from typing import Dict, Any, List
from dotenv import load_dotenv

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT_DIR, ".env"), override=True)

logger = logging.getLogger(__name__)


def _obter_credenciais_meta() -> tuple[str, str, str]:
    token = (
        os.getenv("INSTAGRAM_ACCESS_TOKEN")
        or os.getenv("IG_ACCESS_TOKEN")
        or os.getenv("META_ACCESS_TOKEN")
        or ""
    ).strip()
    account_id = (
        os.getenv("INSTAGRAM_ACCOUNT_ID")
        or os.getenv("IG_ACCOUNT_ID")
        or os.getenv("META_ACCOUNT_ID")
        or ""
    ).strip()
    version = os.getenv("META_GRAPH_API_VERSION", "v21.0").strip()
    return token, account_id, version


def buscar_insights_midia(base_url: str, media_id: str, access_token: str) -> Dict[str, int]:
    """Consulta alcance (reach), salvamentos (saved) e compartilhamentos (shares) via /insights."""
    url = f"{base_url}/{media_id}/insights"
    params = {
        "metric": "reach,saved,shares",
        "access_token": access_token,
    }
    try:
        r = requests.get(url, params=params, timeout=15)
        if r.status_code == 200:
            metricas = {}
            for item in r.json().get("data", []):
                nome = item.get("name")
                valores = item.get("values", [])
                if nome and valores:
                    metricas[nome] = int(valores[0].get("value", 0) or 0)
            return metricas
    except Exception as e:
        logger.warning(f"Insights indisponíveis para {media_id}: {e}")
    return {}


def _coletar_metricas_youtube(limite: int = 20) -> List[Dict[str, Any]]:
    """Coleta estatísticas recentes do YouTube Data API v3 se token_youtube.json existir."""
    token_candidates = [
        os.path.join(ROOT_DIR, "token_youtube.json"),
        os.path.join(ROOT_DIR, "config", "token_youtube.json"),
    ]
    token_file = next((tc for tc in token_candidates if os.path.exists(tc)), None)
    if not token_file:
        return []

    try:
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request

        scopes = [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube",
        ]
        creds = Credentials.from_authorized_user_file(token_file, scopes)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_file, "w", encoding="utf-8") as f:
                f.write(creds.to_json())

        if not creds or not creds.valid:
            return []

        youtube = build("youtube", "v3", credentials=creds)
        res_canal = youtube.channels().list(mine=True, part="contentDetails").execute()
        items_canal = res_canal.get("items", [])
        if not items_canal:
            return []

        uploads_id = items_canal[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        res_pl = youtube.playlistItems().list(
            playlistId=uploads_id,
            part="contentDetails",
            maxResults=min(limite, 50),
        ).execute()

        video_ids = [
            it["contentDetails"]["videoId"]
            for it in res_pl.get("items", [])
            if it.get("contentDetails", {}).get("videoId")
        ]
        if not video_ids:
            return []

        res_v = youtube.videos().list(
            part="snippet,statistics",
            id=",".join(video_ids),
        ).execute()

        lista_yt = []
        for item in res_v.get("items", []):
            snip = item.get("snippet", {})
            stats = item.get("statistics", {})
            views = int(stats.get("viewCount", 0) or 0)
            likes = int(stats.get("likeCount", 0) or 0)
            comments = int(stats.get("commentCount", 0) or 0)
            score_yt = views + (comments * 10) + (likes * 3)
            lista_yt.append({
                "id": item.get("id", ""),
                "titulo": (snip.get("title") or "Sem título")[:80],
                "views": views,
                "likes": likes,
                "comments": comments,
                "score": score_yt,
            })
        return lista_yt
    except Exception as e:
        logger.warning(f"Aviso ao coletar métricas do YouTube: {e}")
        return []


def atualizar_metricas_publicacoes(limite: int = 25) -> Dict[str, Any]:
    """
    Coleta métricas recentes do Instagram (Meta Graph API) e YouTube (Data API v3),
    salva data/insights_resumo.json para o Gemini e envia relatório no Telegram.
    """
    access_token, account_id, graph_version = _obter_credenciais_meta()
    registros_ig: List[Dict[str, Any]] = []

    if access_token and account_id:
        base_url = f"https://graph.facebook.com/{graph_version}"
        url_media = f"{base_url}/{account_id}/media"
        params = {
            "fields": "id,caption,media_type,timestamp,permalink,like_count,comments_count",
            "limit": limite,
            "access_token": access_token,
        }
        try:
            r = requests.get(url_media, params=params, timeout=20)
            if r.status_code == 200:
                for m in r.json().get("data", []):
                    media_id = m.get("id")
                    if not media_id:
                        continue
                    likes = int(m.get("like_count", 0) or 0)
                    comments = int(m.get("comments_count", 0) or 0)
                    insights = buscar_insights_midia(base_url, media_id, access_token)
                    reach = insights.get("reach", 0)
                    saved = insights.get("saved", 0)
                    shares = insights.get("shares", 0)
                    score = reach + (shares * 10) + (saved * 8) + (comments * 5) + likes
                    caption = (m.get("caption") or "Sem legenda").strip()
                    primeira_linha = caption.splitlines()[0][:85] if caption else "Sem legenda"

                    registros_ig.append({
                        "id": media_id,
                        "media_type": m.get("media_type", ""),
                        "timestamp": m.get("timestamp", ""),
                        "permalink": m.get("permalink", ""),
                        "referencia": primeira_linha,
                        "likes": likes,
                        "comments": comments,
                        "reach": reach,
                        "saved": saved,
                        "shares": shares,
                        "score": score,
                    })
            else:
                logger.warning(f"Erro Meta API ({r.status_code}): {r.text[:200]}")
        except Exception as e:
            logger.warning(f"Falha de conexão com a Meta API: {e}")

    registros_yt = _coletar_metricas_youtube(limite=limite)

    if not registros_ig and not registros_yt:
        msg = "Nenhuma métrica coletada (verifique credenciais Meta/YouTube)."
        logger.warning(msg)
        return {"status": "error", "message": msg}

    texto_resumo = _salvar_resumo_ia(registros_ig, registros_yt)
    logger.info(f"Métricas sincronizadas: {len(registros_ig)} posts IG | {len(registros_yt)} vídeos YT.")

    return {
        "status": "success",
        "updated_ig": len(registros_ig),
        "updated_yt": len(registros_yt),
        "arquivo_resumo": os.path.join("data", "insights_resumo.json"),
        "preview": texto_resumo[:300],
    }


def _salvar_resumo_ia(registros_ig: List[Dict[str, Any]], registros_yt: List[Dict[str, Any]]) -> str:
    linhas = []
    melhores_ig, piores_ig = [], []
    melhores_yt = []

    if registros_ig:
        ordenados_ig = sorted(registros_ig, key=lambda x: x["score"], reverse=True)
        melhores_ig = ordenados_ig[:5]
        piores_ig = ordenados_ig[-3:] if len(ordenados_ig) >= 6 else []

        linhas.append("TOP POSTS INSTAGRAM (replicar gancho e curiosidade):")
        for m in melhores_ig:
            linhas.append(
                f"- {m['referencia']} | Alcance: {m['reach']} | Shares: {m['shares']} | "
                f"Salvos: {m['saved']} | Likes: {m['likes']}"
            )
        if piores_ig:
            linhas.append("\nPOSTS INSTAGRAM COM MENOR TRAÇÃO (evitar):")
            for p in piores_ig:
                linhas.append(f"- {p['referencia']} | Alcance: {p['reach']} | Likes: {p['likes']}")

    if registros_yt:
        ordenados_yt = sorted(registros_yt, key=lambda x: x["score"], reverse=True)
        melhores_yt = ordenados_yt[:5]
        linhas.append("\nTOP VÍDEOS YOUTUBE (maior CTR/visualizações):")
        for y in melhores_yt:
            linhas.append(
                f"- {y['titulo']} | Views: {y['views']} | Likes: {y['likes']} | Comentários: {y['comments']}"
            )

    texto_resumo = "\n".join(linhas)

    pasta_data = os.path.join(ROOT_DIR, "data")
    os.makedirs(pasta_data, exist_ok=True)
    caminho_json = os.path.join(pasta_data, "insights_resumo.json")

    with open(caminho_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "atualizado_em": datetime.now().isoformat(),
                "total_ig": len(registros_ig),
                "total_yt": len(registros_yt),
                "melhores_ig": melhores_ig,
                "piores_ig": piores_ig,
                "melhores_yt": melhores_yt,
                "texto_resumo": texto_resumo,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    try:
        from core.telegram_notifier import notificar_metricas
        notificar_metricas(registros_ig, melhores_ig, piores_ig, registros_yt, melhores_yt)
    except Exception as e_tg:
        logger.warning(f"Aviso ao notificar métricas no Telegram: {e_tg}")

    return texto_resumo


def gerar_resumo_para_ia(limite: int = 20) -> str:
    caminho_json = os.path.join(ROOT_DIR, "data", "insights_resumo.json")
    if os.path.exists(caminho_json):
        try:
            with open(caminho_json, "r", encoding="utf-8") as f:
                return json.load(f).get("texto_resumo", "")
        except Exception:
            pass
    atualizar_metricas_publicacoes(limite=limite)
    if os.path.exists(caminho_json):
        with open(caminho_json, "r", encoding="utf-8") as f:
            return json.load(f).get("texto_resumo", "")
    return ""