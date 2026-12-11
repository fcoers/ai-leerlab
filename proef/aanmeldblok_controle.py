# Controle aanmeldblok nieuwsbrief (klus 1641). Gebruik: bouw met een nep-Brevo-adres in site.json, dan
#   <venv-python> proef/aanmeldblok_controle.py <public> <map-voor-schermen>
# Brevo wordt nagebootst met page.route; er gaat niets naar Brevo.
import json, subprocess, sys, time, os
from playwright.sync_api import sync_playwright

PUB = sys.argv[1]
OUT = sys.argv[2]
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "-d", PUB], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
BASE = "http://localhost:8765"
ok, fout = [], []
def check(naam, waar):
    (ok if waar else fout).append(naam)

posts = []
def brevo(antwoord):
    def h(route, req):
        posts.append((req.url, req.post_data_buffer and len(req.post_data_buffer), req.headers.get("cookie")))
        if antwoord == "net":
            return route.abort()
        route.fulfill(status=200, content_type="application/json",
                      headers={"Access-Control-Allow-Origin": BASE},
                      body=json.dumps(antwoord))
    return h

try:
    with sync_playwright() as p:
        for naam, bt in (("webkit", p.webkit), ("chromium", p.chromium)):
            b = bt.launch()
            for w in (390, 1440):
                for rm in ("no-preference", "reduce"):
                    c = b.new_context(viewport={"width": w, "height": 900}, reduced_motion=rm)
                    pg = c.new_page(); posts.clear()
                    pg.route("**/*sibforms.com/**", brevo({"success": True, "message": "ok"}))
                    pg.goto(BASE + "/leren/human-ai-labels/")
                    tag = f"{naam}-{w}-{rm}"
                    check(f"{tag} geen overloop", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                    nb = pg.locator(".nb")
                    nb.scroll_into_view_if_needed()
                    # banner zichtbaar? dan mag hij het blok niet blijvend bedekken: kies Nee als die er is
                    pg.wait_for_selector('.toestemming-binnen', timeout=3000)
                    pg.evaluate("scrollTo(0, 0)")
                    pg.focus('#nb-mail'); pg.wait_for_timeout(900)
                    vrij = pg.evaluate("document.querySelector('.nb-form').getBoundingClientRect().bottom <= document.querySelector('.toestemming-binnen').getBoundingClientRect().top")
                    check(f"{tag} formulier boven melding na focus", vrij)
                    # fout: leeg/half adres
                    pg.fill("#nb-mail", "frits@")
                    pg.click(".nb button[type=submit]")
                    check(f"{tag} fout-stand", nb.get_attribute("data-staat") == "fout")
                    check(f"{tag} aria-invalid", pg.get_attribute("#nb-mail", "aria-invalid") == "true")
                    check(f"{tag} focus op veld", pg.evaluate("document.activeElement.id") == "nb-mail")
                    check(f"{tag} geen post bij fout", len(posts) == 0)
                    pg.screenshot(path=f"{OUT}/{tag}-fout.png", clip=None, full_page=False)
                    pg.type("#nb-mail", "x")
                    check(f"{tag} fout weg bij typen", nb.get_attribute("data-staat") == "leeg")
                    pg.fill("#nb-mail", "  proef.k1641@example.org ")
                    pg.keyboard.press("Enter")
                    pg.wait_for_function("document.querySelector('.nb').dataset.staat==='klaar'", timeout=4000)
                    check(f"{tag} klaar-stand", True)
                    check(f"{tag} adres getoond", pg.inner_text("[data-adres]") == "proef.k1641@example.org")
                    check(f"{tag} focus op status", pg.evaluate("document.activeElement.classList.contains('nb-klaar')"))
                    check(f"{tag} post naar brevo isAjax", posts and "isAjax=1" in posts[-1][0])
                    check(f"{tag} geen cookie mee", posts and not posts[-1][2])
                    pg.wait_for_timeout(700)
                    check(f"{tag} min-height terug", pg.evaluate("getComputedStyle(document.querySelector('.nb')).minHeight") in ("0px", "auto"))
                    pg.screenshot(path=f"{OUT}/{tag}-klaar.png")
                    pg.click("[data-opnieuw]")
                    check(f"{tag} opnieuw", nb.get_attribute("data-staat") == "leeg" and pg.evaluate("document.activeElement.id") == "nb-mail")
                    # brevo-fout en netwerkfout
                    pg.unroute("**/*sibforms.com/**")
                    pg.route("**/*sibforms.com/**", brevo({"success": False, "errors": {"EMAIL": "x"}}))
                    pg.fill("#nb-mail", "proef.k1641@example.org"); pg.click(".nb button[type=submit]")
                    pg.wait_for_function("document.querySelector('.nb').dataset.staat==='fout'", timeout=4000)
                    check(f"{tag} brevo adresfout", "volledig" in pg.inner_text(".nb-fout span"))
                    pg.unroute("**/*sibforms.com/**")
                    pg.route("**/*sibforms.com/**", brevo("net"))
                    pg.fill("#nb-mail", "proef.k1641@example.org"); pg.click(".nb button[type=submit]")
                    pg.wait_for_function("document.querySelector('.nb').dataset.staat==='fout'", timeout=4000)
                    check(f"{tag} netwerkfout", "lukte nu niet" in pg.inner_text(".nb-fout span"))
                    # /nieuws: opvouwregel
                    pg.goto(BASE + "/nieuws/")
                    check(f"{tag} nieuws dicht", not pg.locator(".nbk .nb").is_visible())
                    pg.focus(".nbk summary"); pg.keyboard.press("Enter")
                    pg.wait_for_timeout(500)
                    check(f"{tag} nieuws open met toets", pg.locator("#nb-mail").is_visible())
                    check(f"{tag} nieuws geen overloop", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                    pg.screenshot(path=f"{OUT}/{tag}-nieuws.png")
                    # maten
                    m = pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
                        return {veld: r('#nb-mail').height, knop: r('.nb .knop').height, sum: r('.nbk summary').height,
                        klein: parseFloat(getComputedStyle(document.querySelector('.nb-klein')).fontSize)} }""")
                    check(f"{tag} maten {m}", m["veld"] >= 44 and m["knop"] >= 44 and m["sum"] >= 44 and m["klein"] >= 15)
                    c.close()
            # zonder JavaScript: gewone post naar brevo
            c = b.new_context(java_script_enabled=False, viewport={"width": 1440, "height": 900})
            pg = c.new_page()
            gezien = []
            pg.route("**/*sibforms.com/**", lambda r, q: (gezien.append((q.method, q.url, q.post_data)), r.fulfill(status=200, content_type="text/html", body='<meta http-equiv="refresh" content="0;url=' + BASE + '/nieuws/aangemeld/#mail">')))
            pg.goto(BASE + "/leren/human-ai-labels/")
            pg.fill("#nb-mail", "proef.k1641@example.org"); pg.click(".nb button[type=submit]")
            pg.wait_for_url("**/nieuws/aangemeld/**")
            check(f"{naam} nojs post", gezien and gezien[0][0] == "POST" and "EMAIL=proef.k1641" in (gezien[0][2] or "") and "isAjax" not in gezien[0][1])
            check(f"{naam} nojs #mail-stand", pg.locator("#mail").is_visible() and not pg.locator(".nf-klaar").is_visible())
            pg.screenshot(path=f"{OUT}/{naam}-nojs-mail.png")
            pg.goto(BASE + "/nieuws/aangemeld/")
            check(f"{naam} nojs aangemeld-stand", pg.locator(".nf-klaar").is_visible() and not pg.locator("#mail").is_visible())
            pg.goto(BASE + "/nieuws/")
            pg.click(".nbk summary"); pg.wait_for_timeout(600)
            check(f"{naam} nojs opvouw open", pg.locator("#nb-mail").is_visible())
            c.close()
            b.close()
finally:
    srv.terminate()
print("goed", len(ok), "fout", len(fout))
for f in fout: print("FOUT", f)
