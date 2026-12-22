#!/usr/bin/env python3
"""Genera archivo-unico/pagina.html, lista para el bloque «Custom HTML» de Impultienda.

Sale de site/ (que no se modifica). Volver a correrlo cada vez que cambie algo ahí:
    python3 archivo-unico/armar.py

Qué cambia respecto de la página publicada:
  - CSS y JS van adentro del HTML.
  - Los botones de compra van a /checkout (o /checkout?cupon=CUPON).
  - Los precios de venta son variables de la tienda: {{price}} y {{original_price}}.
  - El % de descuento se calcula desde esos dos precios.
  - No está la preventa vencida (precio viejo y cuenta regresiva).
  - No tiene nada del píxel de Meta: ya viene integrado en Impultienda.

Imágenes y videos: apuntan a ezesoruco.com. Si se suben a Recursos de Impultienda, pegar
sus direcciones (una por línea) en archivo-unico/recursos.txt y se usan esas.
"""
import re
from pathlib import Path

CUPON = ""  # Ej: "CODIGO" -> /checkout?cupon=CODIGO. Vacío = sin cupón.

BASE = "https://ezesoruco.com/"
AQUI = Path(__file__).resolve().parent
SITE = AQUI.parent / "site"
CHECKOUT = "/checkout" + (f"?cupon={CUPON}" if CUPON else "")


def leer(ruta):
    return (SITE / ruta).read_text(encoding="utf-8").strip()


def cambiar(texto, viejo, nuevo, veces=1):
    """Reemplazo exacto. Si site/ cambió y no coincide, avisa en vez de salir mal."""
    n = texto.count(viejo)
    if n != veces:
        raise SystemExit(f"Esperaba {veces} coincidencia(s) y hubo {n}: {viejo[:90]}")
    return texto.replace(viejo, nuevo)


def cambiar_re(texto, patron, nuevo):
    texto, n = re.subn(patron, lambda m: nuevo, texto, flags=re.S)
    if n != 1:
        raise SystemExit(f"Esperaba 1 coincidencia y hubo {n}: {patron[:90]}")
    return texto


def quitar_preventa(html):
    """Saca cada elemento con la clase promo-only, con todo lo que tiene adentro."""
    while m := re.search(r'<(\w+) class="[^"]*\bpromo-only\b[^"]*"[^>]*>', html):
        nivel = 0
        for t in re.finditer(rf"<(/?){m[1]}\b[^>]*>", html[m.start():]):
            nivel += -1 if t[1] else 1
            if nivel == 0:
                html = html[:m.start()] + html[m.start() + t.end():]
                break
        else:
            raise SystemExit("Elemento de preventa sin cerrar")
    return html


# ---------- HTML ----------
html = quitar_preventa(leer("index.html"))
html = cambiar(html, 'classList.add("js")', 'classList.add("js", "is-expired")')
html = cambiar(html, "<span data-post-price>USD [PENDIENTE]</span>", "{{price}}", 3)
html = cambiar(html, "<s>USD 66</s>", "<s>{{original_price}}</s>")
html = cambiar(html, '<s class="price__strike">USD 66</s>', '<s class="price__strike">{{original_price}}</s>')
html = cambiar(html, "en lugar de USD 66,", "en lugar de {{original_price}},")
html = cambiar(html, "<b>· 65% OFF</b>", "<b>· <span data-desc>65%</span> OFF</b>")
html = cambiar(html, "tenés el 65% OFF:", "tenés el <span data-desc>65%</span> OFF:")
html = cambiar(html, 'aria-label="65% de descuento"><b>65%</b>', 'data-desc-label aria-label="65% de descuento"><b data-desc>65%</b>')
html, n = re.subn(r'href="#" data-checkout="(\w+)"', rf'href="{CHECKOUT}" data-lugar="\1"', html)
if n != 4 or "data-checkout" in html:
    raise SystemExit(f"Esperaba 4 botones de compra y hubo {n}")

# ---------- Configuración ----------
config = leer("assets/js/config.js")
config = cambiar_re(config, r"  // Checkout \(todos.*?(?=  // Lugares que QUEDAN)",
                    "  // El checkout y los precios los maneja Impultienda.\n\n")
config = cambiar(config, '  precioDespuesCupos: "USD 66",\n', "")
config = cambiar(config, "En 0 la página avisa que se terminaron: ese día subí el precio también en Impultienda.",
                 "En 0 la página avisa que se terminaron: ese día subí el precio en Impultienda.")

# ---------- main.js ----------
js = leer("assets/js/main.js")
js = cambiar_re(js, r"  const checkoutHref = \(\(\) => \{.*?rel = \"noopener\"; \}\);\n", """\
  // El botón ya trae /checkout en el HTML. Acá solo se suman las etiquetas del anuncio.
  $$("[data-lugar]").forEach((a) => {
    const url = new URL(a.getAttribute("href"), location.origin);
    new URLSearchParams(location.search).forEach((v, k) => { if (/^utm_|^fbclid$/.test(k)) url.searchParams.set(k, v); });
    a.setAttribute("href", url.pathname + url.search);
  });

  /* ---------------- Precios de la tienda ---------------- */
  // "AR$ 13.919" -> 13919 · "USD 23,50" -> 23.5 (3 dígitos después del separador = miles)
  const importe = (t) => {
    const m = String(t || "").match(/\\d[\\d.,\\s\\u00a0\\u202f]*/);
    if (!m) return NaN;
    const s = m[0].replace(/[\\s\\u00a0\\u202f]/g, "").replace(/[.,]+$/, "");
    const dec = s.match(/[.,](\\d{1,2})$/);
    const entero = (dec ? s.slice(0, -dec[0].length) : s).replace(/[.,]/g, "");
    return Number(entero + (dec ? "." + dec[1] : ""));
  };
  const tienda = (k) => ($(`[data-tienda="${k}"]`) || {}).textContent || "";
  const precio = importe(tienda("precio")), antes = importe(tienda("antes"));
  const desc = antes > precio && precio > 0 ? Math.round((1 - precio / antes) * 100) + "%" : "65%";
  $$("[data-desc]").forEach((el) => { el.textContent = desc; });
  $$("[data-desc-label]").forEach((el) => el.setAttribute("aria-label", `${desc} de descuento`));
""")
js = cambiar(js, 'String(C.precioDespuesCupos || "").trim()', 'tienda("antes").trim()')
js = cambiar(js, '" con el 65% OFF."', '` con el ${desc} OFF.`')
js = cambiar(js, '"Se terminaron los lugares con el 65% OFF."', '`Se terminaron los lugares con el ${desc} OFF.`')
# Sin nada del píxel: ya viene integrado en Impultienda.
js = cambiar(js, " · Píxel de Meta\n", "\n")
js = cambiar_re(js, r"\n  /\* -+ Píxel de Meta -+ \*/.*(?=\}\)\(\);$)", "")
js = cambiar(js, "$$(\"[data-checkout]\")", "$$(\"[data-lugar]\")")

# ---------- Armado ----------
css = leer("assets/css/styles.css")
# El validador de Impultienda rechaza direcciones sueltas en el código, aunque no carguen nada.
css = cambiar(css, "http://www.w3.org/2000/svg", "http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg", 2)
for nombre, codigo in (("config.js", config), ("main.js", js)):
    if "</script" in codigo.lower():
        raise SystemExit(f"{nombre} contiene </script y cortaría el HTML")

precios = """\
  <div hidden>
    <span data-tienda="precio">{{price}}</span>
    <span data-tienda="antes">{{original_price}}</span>
  </div>
"""
html = cambiar_re(html, r'<link rel="stylesheet" href="assets/css/styles\.css[^"]*">', f"<style>\n{css}\n</style>")
html = cambiar_re(html, r'[ \t]*<script src="assets/js/config\.js[^"]*"></script>\n', "")
html = cambiar_re(html, r'[ \t]*<script src="assets/js/main\.js[^"]*" defer></script>\n', "")
# Al final del body: adentro del HTML no existe defer.
html = cambiar(html, "</body>", f"{precios}<script>\n{config}\n</script>\n<script>\n{js}\n</script>\n</body>")

# ---------- Imágenes y videos ----------
lista = AQUI / "recursos.txt"
recursos = [u.strip() for u in lista.read_text(encoding="utf-8").splitlines() if u.strip()] if lista.exists() else []
faltan = set()


def direccion(ruta):
    archivo = ruta.split("?")[0].rsplit("/", 1)[-1]
    # Recursos guarda cada archivo como <fecha>_<nombre>
    hay = [u for u in recursos if re.fullmatch(rf"(?:\d+_)?{re.escape(archivo)}", u.split("?")[0].rsplit("/", 1)[-1])]
    if len(hay) > 1:
        raise SystemExit(f"{archivo} está repetido en recursos.txt")
    if not hay:
        faltan.add(archivo)
    return hay[0] if hay else BASE + ruta


html = re.sub(r'"(assets/(?:img|video)/[^"]+\.\w+(?:\?[^"]*)?)"', lambda m: f'"{direccion(m[1])}"', html)
html = re.sub(r'href="((?:favicon|apple-touch-icon)[^"]*)"', lambda m: f'href="{direccion(m[1])}"', html)

(AQUI / "pagina.html").write_text(html + "\n", encoding="utf-8")
print(f"Listo: pagina.html ({len(html.encode()) // 1024} KB) · botones a {CHECKOUT}")
if recursos:
    print("Todavía en ezesoruco.com:", ", ".join(sorted(faltan)) or "nada")
