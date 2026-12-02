import json
import os
import re
import time
from bs4 import BeautifulSoup
import requests

ARQUIVO_PRODUTOS = "produtos.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
}


def formatar_brl(valor):
    try:
        num = float(valor)
        if num <= 0:
            return "Ver oferta"
        texto = f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {texto}"
    except Exception:
        return "Ver oferta"


def gerar_legenda(titulo, preco):
    trecho_preco = f" por apenas {preco}" if preco and preco != "Ver oferta" else ""
    return (
        f"Confira esta oferta: {titulo}{trecho_preco}! "
        "Produto selecionado com entrega rápida. Clique no botão azul para finalizar sua compra "
        "com total segurança diretamente no site ou aplicativo oficial do Mercado Livre."
    )


def resolver_link_e_dados(link_curto):
    resp = requests.get(link_curto, headers=HEADERS, allow_redirects=True, timeout=20)
    url_final = resp.url
    html = resp.text

    match_mlb = re.search(r"MLB-?(\d{7,12})", url_final + " " + html, re.IGNORECASE)
    titulo = ""
    preco = ""
    imagem = ""

    if match_mlb:
        item_id = f"MLB{match_mlb.group(1)}"
        api_resp = requests.get(f"https://api.mercadolibre.com/items/{item_id}", headers=HEADERS, timeout=15)
        if api_resp.ok:
            item = api_resp.json()
            titulo = (item.get("title") or "").strip()
            preco = formatar_brl(item.get("price"))
            fotos = item.get("pictures") or []
            if fotos:
                imagem = fotos[0].get("secure_url") or fotos[0].get("url") or ""
            elif item.get("thumbnail"):
                imagem = item["thumbnail"].replace("-I.jpg", "-O.jpg")

    if not titulo or not imagem:
        soup = BeautifulSoup(html, "html.parser")
        if not titulo:
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                titulo = re.sub(r"\s*\|\s*MercadoLivre.*$", "", og_title["content"], flags=re.I).strip()
        if not imagem:
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                imagem = og_img["content"].strip()
        if not preco or preco == "Ver oferta":
            meta_preco = soup.find("meta", attrs={"itemprop": "price"}) or soup.find("meta", property="product:price:amount")
            if meta_preco and meta_preco.get("content"):
                preco = formatar_brl(meta_preco["content"])

    if not titulo:
        titulo = "Produto Mercado Livre"
    if not preco:
        preco = "Ver oferta"

    return {
        "id": int(time.time() * 1000),
        "link": link_curto,
        "nome": titulo,
        "preco": preco,
        "imagem": imagem,
        "legenda": gerar_legenda(titulo, preco),
        "cliques": 0,
        "feedbacks": 0,
    }


def main():
    link = (os.environ.get("LINK_AFILIADO") or "").strip()
    if not link:
        raise ValueError("LINK_AFILIADO não informado.")

    if os.path.exists(ARQUIVO_PRODUTOS):
        with open(ARQUIVO_PRODUTOS, "r", encoding="utf-8") as f:
            try:
                produtos = json.load(f)
                if not isinstance(produtos, list):
                    produtos = []
            except json.JSONDecodeError:
                produtos = []
    else:
        produtos = []

    novo_item = resolver_link_e_dados(link)
    produtos.insert(0, novo_item)

    with open(ARQUIVO_PRODUTOS, "w", encoding="utf-8") as f:
        json.dump(produtos, f, ensure_ascii=False, indent=2)

    print("Produto adicionado:", novo_item["nome"], "-", novo_item["preco"])


if __name__ == "__main__":
    main()
