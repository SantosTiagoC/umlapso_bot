import os
import json
import html
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent


def _carregar_envs():
    candidatos = [
        ROOT_DIR / "config" / "config.env",
        ROOT_DIR / "config" / ".env",
        ROOT_DIR / "config.env",
        ROOT_DIR / ".env",
    ]
    for c in candidatos:
        if c.exists():
            load_dotenv(c, override=True)


def _obter_credenciais():
    _carregar_envs()
    token = (
        os.getenv("TELEGRAM_BOT_TOKEN")
        or os.getenv("TELEGRAMBOTTOKEN")
        or ""
    ).strip().strip('"').strip("'")
    chat_id = (
        os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAMCHATID")
        or ""
    ).strip().strip('"').strip("'")
    return token, chat_id


def _enviar_mensagem(texto: str, botoes: list = None) -> bool:
    token, chat_id = _obter_credenciais()
    if not token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    if botoes:
        payload["reply_markup"] = {"inline_keyboard": botoes}

    try:
        resp = requests.post(url, json=payload, timeout=15)
        return resp.status_code == 200
    except Exception as e:
        print(f"[*] Aviso Telegram (sendMessage não bloqueante): {e}")
        return False


def _enviar_foto(caminho_foto: str, legenda: str, botoes: list = None) -> bool:
    token, chat_id = _obter_credenciais()
    if not token or not chat_id:
        return False

    if not caminho_foto or not os.path.isfile(caminho_foto):
        return _enviar_mensagem(legenda, botoes)

    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    data = {
        "chat_id": chat_id,
        "caption": legenda[:1024],
        "parse_mode": "HTML",
    }
    if botoes:
        data["reply_markup"] = json.dumps({"inline_keyboard": botoes})

    try:
        with open(caminho_foto, "rb") as foto:
            resp = requests.post(url, data=data, files={"photo": foto}, timeout=30)
            if resp.status_code == 200:
                return True
    except Exception as e:
        print(f"[*] Aviso Telegram sendPhoto falhou ({e}). Tentando fallback em texto...")

    return _enviar_mensagem(legenda, botoes)


def notificar_fim_ciclo(
    titulo: str,
    tema: str,
    link_instagram: str | None = None,
    link_tiktok: str | None = None,
    link_youtube: str | None = None,
    tempo_segundos: float = 0,
    cover_frame: str | None = None,
    dry_run: bool = False,
    nota_retencao: int | None = None,
) -> bool:
    """Notifica a conclusão da postagem com capa, nota de retenção IA e botões diretos."""
    try:
        _carregar_envs()
        duracao_str = f"{int(tempo_segundos // 60)}m {int(tempo_segundos % 60)}s" if tempo_segundos > 0 else "N/A"
        handle_tk = (os.getenv("TIKTOK_HANDLE") or "um.lapso").strip().lstrip("@")

        botoes = []
        linha_botoes = []
        if link_instagram and link_instagram.startswith("http"):
            linha_botoes.append({"text": "📸 Instagram", "url": link_instagram})
        if link_youtube and link_youtube.startswith("http"):
            linha_botoes.append({"text": "▶️ YouTube", "url": link_youtube})
        if link_tiktok:
            tk_url = link_tiktok if link_tiktok.startswith("http") else f"https://www.tiktok.com/@{handle_tk}"
            linha_botoes.append({"text": "🎵 TikTok", "url": tk_url})

        if linha_botoes:
            botoes.append(linha_botoes)

        redes_ativas = []
        if link_instagram:
            redes_ativas.append("Instagram Reels")
        if link_youtube:
            redes_ativas.append("YouTube Shorts")
        if link_tiktok:
            redes_ativas.append("TikTok")
        redes_str = ", ".join(redes_ativas) if redes_ativas else "Publicação Concluída"

        status_header = "SIMULAÇÃO (DRY-RUN)" if dry_run else "VÍDEO PUBLICADO COM SUCESSO"
        linha_nota = f"<b>🧠 Retenção Gemini:</b> {nota_retencao}/10\n" if nota_retencao else ""

        legenda = (
            f"<b>✅ UMLAPSO BOT (@um.lapso) | {status_header}!</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>🎬 Título:</b> <code>{html.escape(titulo[:75])}</code>\n"
            f"<b>🌌 Tema:</b> {html.escape(tema[:100])}\n"
            f"{linha_nota}"
            f"<b>🌐 Redes:</b> {redes_str}\n"
            f"<b>⏱️ Duração do Ciclo:</b> {duracao_str}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        )
        if dry_run:
            legenda += "<i>🧪 Simulação finalizada. Vídeo e copys validados.</i>"
        else:
            legenda += "<i>🚀 Vídeo publicado e distribuído nas redes sociais!</i>"

        sucesso = _enviar_foto(cover_frame, legenda, botoes)
        if sucesso:
            print("[+] [Telegram] Notificação de publicação enviada com sucesso!")
        return sucesso
    except Exception as e:
        print(f"[*] Aviso Telegram notificar_fim_ciclo: {e}")
        return False


def notificar_erro(erro: str, tema: str = "") -> bool:
    """Notifica erro crítico no Telegram."""
    try:
        texto = (
            f"<b>❌ UMLAPSO BOT (@um.lapso) | ALERTA DE ERRO</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>🌌 Tema:</b> {html.escape(tema or 'N/A')}\n"
            f"<b>⚠️ Detalhes:</b> <code>{html.escape(str(erro)[:500])}</code>\n"
            f"<b>🕒 Horário:</b> {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<i>Verifique os logs na VPS: tail -f /home/umlapso_bot/logs/bot.log</i>"
        )
        return _enviar_mensagem(texto)
    except Exception as e:
        print(f"[*] Aviso Telegram notificar_erro: {e}")
        return False


def notificar_metricas(
    registros_ig: list,
    melhores_ig: list,
    piores_ig: list | None = None,
    registros_yt: list | None = None,
    melhores_yt: list | None = None,
) -> bool:
    """Envia relatório consolidado de métricas (Instagram + YouTube) no Telegram."""
    try:
        linhas = [
            "<b>📊 UMLAPSO BOT (@um.lapso) | MÉTRICAS</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]

        if registros_ig:
            total_reach = sum(r.get("reach", 0) for r in registros_ig)
            total_likes = sum(r.get("likes", 0) for r in registros_ig)
            total_saved = sum(r.get("saved", 0) for r in registros_ig)
            total_shares = sum(r.get("shares", 0) for r in registros_ig)
            linhas.extend([
                f"<b>📸 INSTAGRAM ({len(registros_ig)} posts):</b>",
                f"   👁️ Alcance: {total_reach:,} | ❤️ {total_likes} | 💾 {total_saved} | 🔁 {total_shares}".replace(",", "."),
            ])
            for idx, m in enumerate(melhores_ig[:3], start=1):
                ref = html.escape(str(m.get("referencia", "Sem título"))[:44])
                linhas.append(f"   {idx}. <code>{ref}</code> (👁️ {m.get('reach', 0)} | 💾 {m.get('saved', 0)})")

        if registros_yt:
            total_views = sum(y.get("views", 0) for y in registros_yt)
            total_yt_likes = sum(y.get("likes", 0) for y in registros_yt)
            linhas.extend([
                "━━━━━━━━━━━━━━━━━━━━━━━━━━",
                f"<b>▶️ YOUTUBE ({len(registros_yt)} vídeos):</b>",
                f"   👁️ Views totais: {total_views:,} | 👍 {total_yt_likes}".replace(",", "."),
            ])
            for idx, y in enumerate((melhores_yt or [])[:3], start=1):
                tit = html.escape(str(y.get("titulo", "Sem título"))[:44])
                linhas.append(f"   {idx}. <code>{tit}</code> (👁️ {y.get('views', 0)} | 👍 {y.get('likes', 0)})")

        linhas.extend([
            "━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"<i>🧠 Loop de IA atualizado em {datetime.now().strftime('%d/%m/%Y %H:%M')}</i>",
        ])

        sucesso = _enviar_mensagem("\n".join(linhas))
        if sucesso:
            print("[+] [Telegram] Relatório de métricas enviado com sucesso!")
        return sucesso
    except Exception as e:
        print(f"[*] Aviso Telegram notificar_metricas: {e}")
        return False