import json
from datetime import datetime, timezone
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

SECCIONES = {
    "personajes": "https://dblegends.net/characters",
    "equipamientos": "https://dblegends.net/equipment",
    "supporters": "https://dblegends.net/supporters",
}


def resumir_muestra(datos):
    texto = json.dumps(datos, ensure_ascii=False)
    if len(texto) > 600:
        return texto[:600] + "..."
    return datos


def crear_capturador(lista_apis):
    def manejar_respuesta(res):
        try:
            url_res = res.url
            ignorar = ("google", "doubleclick", "analytics", "facebook", "adsystem", "youtube", "sentry")
            if any(palabra in url_res.lower() for palabra in ignorar):
                return

            tipo = res.headers.get("content-type", "").lower()
            if "json" in tipo or ".json" in url_res.lower():
                info = {"url": url_res, "status": res.status}
                try:
                    datos = res.json()
                    if isinstance(datos, list):
                        info["tipo_dato"] = f"lista ({len(datos)} elementos)"
                    elif isinstance(datos, dict):
                        info["tipo_dato"] = f"diccionario (claves: {list(datos.keys())[:10]})"
                    info["muestra"] = resumir_muestra(datos)
                except Exception:
                    pass
                lista_apis.append(info)
        except Exception:
            pass

    return manejar_respuesta


def extraer_elementos(html, url_base):
    soup = BeautifulSoup(html, "html.parser")
    for etiqueta in soup(["script", "style", "nav", "footer", "header"]):
        etiqueta.decompose()

    elementos = []
    vistos = set()

    for enlace in soup.find_all("a", href=True):
        href = urljoin(url_base, enlace["href"])
        if not href.startswith("https://dblegends.net/"):
            continue

        texto = " ".join(enlace.get_text(" ", strip=True).split())
        img = enlace.find("img")
        imagen = None
        if img:
            src = img.get("src") or img.get("data-src")
            if src:
                imagen = urljoin(url_base, src)
            if not texto and img.get("alt"):
                texto = img.get("alt").strip()

        clave = (href, texto)
        if (texto or imagen) and clave not in vistos:
            vistos.add(clave)
            elementos.append({
                "nombre": texto,
                "url": href,
                "imagen": imagen,
            })

    lineas = [l.strip() for l in soup.get_text(separator="\n").splitlines() if l.strip()]
    return {
        "elementos": elementos,
        "texto_resumen": lineas[:25],
    }


def main():
    resultado = {
        "ultima_actualizacion": datetime.now(timezone.utc).isoformat(),
        "secciones": {},
    }

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        contexto = navegador.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )

        for nombre, url in SECCIONES.items():
            apis_detectadas = []
            pagina = contexto.new_page()
            pagina.on("response", crear_capturador(apis_detectadas))

            try:
                pagina.goto(url, wait_until="domcontentloaded", timeout=30000)
                try:
                    pagina.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    pass
                pagina.wait_for_timeout(6000)
                pagina.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                pagina.wait_for_timeout(2000)

                html = pagina.content()
                titulo = pagina.title()
                extraido = extraer_elementos(html, url)

                resultado["secciones"][nombre] = {
                    "url": url,
                    "titulo_pagina": titulo,
                    "total_elementos": len(extraido["elementos"]),
                    "apis_detectadas": apis_detectadas,
                    "elementos": extraido["elementos"],
                    "texto_resumen": extraido["texto_resumen"],
                }
            except Exception as error:
                resultado["secciones"][nombre] = {
                    "url": url,
                    "error": str(error),
                }
            finally:
                pagina.close()

        navegador.close()

    with open("data.json", "w", encoding="utf-8") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
