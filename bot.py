#!/usr/bin/env python3
"""Bot de pauta da Debrief: lê feeds RSS e avisa no Discord o que há de novo."""
import calendar, json, os, re, time, urllib.parse, urllib.request
from pathlib import Path
import feedparser

def gnews(busca):
    q = urllib.parse.quote(busca + " when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"

# Edite aqui o que o bot acompanha
FEEDS = {
    "HLTV (CS2)": "https://www.hltv.org/rss/news",
    "Dot Esports": "https://dotesports.com/feed",
    "BR: CS2": gnews('CS2 (FURIA OR MIBR OR paiN OR "IEM Rio")'),
    "BR: Valorant": gnews("Valorant esports (LOUD OR VCT)"),
    "BR: LoL": gnews("CBLOL OR LTA League of Legends"),
    "BR: geral": gnews("esports OR \"esportes eletrônicos\""),
}
MAX_HORAS = 12   # ignora notícia mais velha que isso
MAX_ENVIOS = 10  # por rodada, para não lotar o chat
ESTADO = Path(os.getenv("ESTADO", "vistos.json"))

def chave(titulo):
    """Título normalizado (sem o ' - Veículo' do Google News) para não repetir."""
    return re.sub(r"\W+", "", titulo.rsplit(" - ", 1)[0].lower())

def coletar(vistos):
    novas, agora = {}, time.time()
    for fonte, url in FEEDS.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 DebriefBot"})
            with urllib.request.urlopen(req, timeout=20) as r:
                itens = feedparser.parse(r.read()).entries
        except Exception as e:
            print(f"[falhou] {fonte}: {e}")
            continue
        print(f"[ok] {fonte}: {len(itens)} itens")
        for i in itens:
            data = i.get("published_parsed") or i.get("updated_parsed")
            if not data or not i.get("link") or not i.get("title"):
                continue
            quando, k = calendar.timegm(data), chave(i.title)
            if agora - quando <= MAX_HORAS * 3600 and k not in vistos:
                novas[k] = (quando, fonte, i.title, i.link)
    return sorted(novas.items(), key=lambda x: x[1][0], reverse=True)

def enviar(fonte, titulo, link):
    texto = f"**{fonte}**\n{titulo}\n{link}"
    url = os.getenv("DISCORD_WEBHOOK")
    if not url:
        print("\n" + texto)
        return
    dados = json.dumps({"content": texto[:2000], "allowed_mentions": {"parse": []}}).encode()
    req = urllib.request.Request(url, dados, {"Content-Type": "application/json", "User-Agent": "DebriefBot/1.0"})
    urllib.request.urlopen(req, timeout=20)

def main():
    vistos = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    try:
        for k, (_, fonte, titulo, link) in coletar(vistos)[:MAX_ENVIOS]:
            enviar(fonte, titulo, link)
            vistos[k] = time.time()
            time.sleep(1)
    finally:  # guarda o que já foi enviado, mesmo se der erro no meio
        limite = time.time() - 7 * 86400
        ESTADO.write_text(json.dumps({k: t for k, t in vistos.items() if t > limite}, indent=0))

if __name__ == "__main__":
    main()
