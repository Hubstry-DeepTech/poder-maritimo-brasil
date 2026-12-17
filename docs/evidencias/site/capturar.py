import asyncio, sys, subprocess, time
from playwright.async_api import async_playwright
SITE = sys.argv[1]; OUT = sys.argv[2]
async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "-d", SITE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    erros = []
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
            for nome, vp, esquema in [("desktop-claro", (1280, 900), "light"), ("desktop-escuro", (1280, 900), "dark"), ("celular", (390, 844), "light")]:
                ctx = await b.new_context(viewport={"width": vp[0], "height": vp[1]}, color_scheme=esquema, device_scale_factor=1)
                pg = await ctx.new_page()
                pg.on("console", lambda m: erros.append(f"{nome} console {m.type}: {m.text}") if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: erros.append(f"{nome} pageerror: {e}"))
                await pg.goto("http://localhost:8765/index.html", wait_until="networkidle")
                await pg.wait_for_timeout(800)
                await pg.screenshot(path=f"{OUT}/{nome}-index.png", full_page=True)
                if nome == "desktop-claro":
                    for sec in ["frota", "propriedade", "naval", "indicadores", "mahan", "downloads"]:
                        await pg.locator(f"#{sec}").screenshot(path=f"{OUT}/painel-{sec}.png")
                    # hover no gráfico naval
                    await pg.locator("#naval").scroll_into_view_if_needed()
                    box = await pg.locator("#g-naval").bounding_box()
                    await pg.mouse.move(box["x"] + box["width"] * 0.55, box["y"] + box["height"] * 0.5)
                    await pg.mouse.move(box["x"] + box["width"] * 0.56, box["y"] + box["height"] * 0.5)
                    await pg.wait_for_timeout(400)
                    await pg.screenshot(path=f"{OUT}/painel-naval-hover-viewport.png")
                    await pg.locator("#naval").screenshot(path=f"{OUT}/painel-naval-hover.png")
                    # filtros
                    await pg.fill("#ano-ini", "1990"); await pg.dispatch_event("#ano-ini", "change")
                    await pg.uncheck("#pais-CHN"); await pg.select_option("#ind-medida", "indice_dependencia")
                    await pg.wait_for_timeout(300)
                    await pg.locator("#indicadores").screenshot(path=f"{OUT}/painel-indicadores-filtrado.png")
                    await pg.goto("http://localhost:8765/metodologia.html", wait_until="networkidle")
                    await pg.wait_for_timeout(500)
                    await pg.screenshot(path=f"{OUT}/metodologia.png", full_page=True)
                await ctx.close()
            await b.close()
    finally:
        srv.terminate()
    print("\n".join(erros) or "sem erros no console")
asyncio.run(main())
