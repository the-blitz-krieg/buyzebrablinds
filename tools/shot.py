import asyncio, sys, os
from playwright.async_api import async_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/tmp/shots"
os.makedirs(OUT, exist_ok=True)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for name, vw, vh, mobile in [("desk", 1440, 900, False), ("mob", 390, 844, True)]:
            ctx = await b.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1 if not mobile else 2, is_mobile=mobile, has_touch=mobile)
            page = await ctx.new_page()
            msgs = []
            page.on("console", lambda m: msgs.append(f"{m.type}: {m.text}"))
            page.on("pageerror", lambda e: msgs.append(f"pageerror: {e}"))
            await page.goto(URL, wait_until="networkidle")
            await page.wait_for_timeout(1200)
            await page.screenshot(path=f"{OUT}/{name}-top.png")
            h = await page.evaluate("document.documentElement.scrollHeight")
            y = 0
            while y < h:
                y += vh * 0.7
                await page.evaluate(f"window.scrollTo(0,{y})")
                await page.wait_for_timeout(120)
            await page.wait_for_timeout(1500)
            await page.evaluate("window.scrollTo(0,0)")
            await page.wait_for_timeout(600)
            sw = await page.evaluate("document.documentElement.scrollWidth")
            print(name, "height", h, "scrollWidth", sw)
            await page.screenshot(path=f"{OUT}/{name}-full.png", full_page=True)
            for m in msgs: print("  ", m)
            await ctx.close()
        await b.close()
asyncio.run(main())
