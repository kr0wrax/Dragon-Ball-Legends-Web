import json
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Sustituye o añade aquí los enlaces exactos de cada sección
# copiados directamente de la barra de direcciones de tu navegador
SECCIONES = {
    "personajes": "https://dblegends.net/characters",
    "equipamientos": "https://dblegends.net/equips",
    "supporters": "https://dblegends.net/supporters",
}


def extraer_texto_limpio(html):
    soup = BeautifulSoup(html, "html.parser")

    # Si la web guarda los datos internos en formato Next.js, los extrae estructurados
    next_data = soup.find("script", id="__NEXT_DATA__")
    datos_internos = None
    if next_data and next_data.string:
        try:
            datos_internos = json.loads(next_data.string)
        except json.JSONDecodeError:
            pass

    # Elimina menús, scripts y estilos para quedarse solo con el texto visible
    for etiqueta in soup(["script", "style", "nav", "footer", "header"]):
        etiqueta.decompose()

    lineas = [linea.strip() for linea in soup.get_text(separator="\n").splitlines()]
    texto_limpio = [linea for linea in lineas if linea]

    return {
        "texto": texto_limpio,
        "datos_internos": datos_internos,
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
        pagina = contexto.new_page()

        for nombre, url in SECCIONES.items():
            try:
                pagina.goto(url, wait_until="domcontentloaded", timeout=30000)
                pagina.wait_for_timeout(4000)  # Espera 4s a que carguen las listas dinámicas
                html = pagina.content()
                titulo = pagina.title()

                extraido = extraer_texto_limpio(html)
                resultado["secciones"][nombre] = {
                    "url": url,
                    "titulo_pagina": titulo,
                    "total_lineas": len(extraido["texto"]),
                    "texto": extraido["texto"],
                    "datos_internos": extraido["datos_internos"],
                }
            except Exception as error:
                resultado["secciones"][nombre] = {
                    "url": url,
                    "error": str(error),
                }

        navegador.close()

    with open("data.json", "w", encoding="utf-8") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
