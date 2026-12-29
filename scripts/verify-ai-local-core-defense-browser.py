"""Actual browser-start seed's first natural late-game local core interception.
No state injection: only the existing native time-advance bridge is used."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):return page.evaluate("seconds=>{window.__TRILANE_TEST__.advanceSeconds(seconds);return window.__TRILANE_TEST__.snapshot()}",n)
        def near(a,b):return math.hypot(a["position"]["x"]-b["position"]["x"],a["position"]["y"]-b["position"]["y"])
        defender_id="hero-verdant-3-3";attacker_id="hero-ember-3-8";core_id="core-verdant-17";target_tick=24415
        first=snap();before=advance((target_tick-1-first["tick"])/30)
        assert before["tick"]==target_tick-1 and before["status"]=="playing",(before["tick"],before["status"])
        ai={h["id"]:h for h in before["aiTactics"]};cores={c["id"]:c for c in before["coreTactics"]}
        defender,attacker,core=ai[defender_id],ai[attacker_id],cores[core_id]
        assert defender["alive"] and attacker["alive"] and core["alive"] and not core["shielded"]
        assert attacker["order"]["type"]=="attack" and attacker["order"]["targetId"]==core_id,attacker
        assert near(defender,attacker)<=defender["attackRange"]+defender["radius"]+attacker["radius"]
        assert near(attacker,core)<=attacker["attackRange"]+attacker["radius"]+core["radius"]
        after=advance(1/30);assert after["tick"]==target_tick
        d=next(h for h in after["aiTactics"] if h["id"]==defender_id);a=next(h for h in after["aiTactics"] if h["id"]==attacker_id)
        assert d["state"]=="defend-core" and d["order"]=={"type":"hold","targetId":attacker_id},d
        assert d["position"]==defender["position"] and d["heroDamage"]>defender["heroDamage"] and a["health"]<attacker["health"],(defender,d,attacker,a)
        assert before["order"]==after["order"] and after["timeScale"]==.5
        assert not errors,errors
        return {"viewport":[w,h],"tick":target_tick,"naturalGameSeconds":after["time"],"actualDefender":defender_id,"actualAttacker":attacker_id,"ownCore":core_id,"actualDefenseDamage":d["heroDamage"]-defender["heroDamage"],"holdNoChase":True,"playerOrderUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            results=[]
            for w,h in [(1368,912),(1024,768)]:
                row=scenario(b,a.url,w,h);print(json.dumps(row),flush=True);results.append(row)
            print(json.dumps({"chromium":b.version,"results":results},indent=2))
        finally:b.close()
if __name__=="__main__":main()
