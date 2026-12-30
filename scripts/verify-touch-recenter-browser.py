"""Actual touch recenter while a native movement order and aim remain active."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={'width':w,'height':h},has_touch=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until='networkidle');page.get_by_test_id('hero-ranger').tap();page.get_by_test_id('start-game').tap();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert page.evaluate('document.pointerLockElement===null')
        page.get_by_test_id('pause-toggle').tap();expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续')
        canvas=page.get_by_test_id('battle-canvas');mm=page.get_by_test_id('minimap');move=page.get_by_test_id('move-target-toggle');center=page.get_by_test_id('recenter-hero');banner=page.get_by_test_id('targeting-status');q=page.get_by_test_id('ability-Q')
        def snap():return page.evaluate('window.__TRILANE_TEST__.snapshot()')
        def dist(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
        def clamp(p):return {'x':max(w/2,min(3200-w/2,p['x'])),'y':max(h/2,min(2200-h/2,p['y']))}
        def maptap(x,y):
            b=mm.bounding_box();p=(b['x']+b['width']*x/3200,b['y']+b['height']*y/2200);assert mm.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',p),(p,b);page.touchscreen.tap(*p);page.wait_for_timeout(150)
        def advance(n):page.evaluate('s=>window.__TRILANE_TEST__.advanceSeconds(s)',n);page.wait_for_timeout(150)
        def offscreen(s):return abs(s['camera']['x']-s['player']['position']['x'])>w/2 or abs(s['camera']['y']-s['player']['position']['y'])>h/2
        def no_change(before,after):
            assert before['tick']==after['tick'] and before['order']==after['order'] and before['player']==after['player'] and before['timeScale']==after['timeScale']==.5
            expect(banner).to_contain_text('贯风箭');expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续')
        def recentered():
            page.wait_for_timeout(150);s=snap();delta=dist(s['camera'],clamp(s['player']['position']));assert delta<2,(s['camera'],s['player']['position']);return s,delta
        initial=snap();move.tap();maptap(1850,1100);assert snap()['order']['type']=='move';advance(3);s=snap();assert s['player']['alive'] and dist(s['player']['position'],initial['player']['position'])>300
        # Touch point-skill aim persists while using ordinary minimap camera
        # movement. Return to hero must not finish that aim or any order.
        q.tap();expect(banner).to_contain_text('贯风箭');maptap(2550,430);before=snap();assert offscreen(before),(before['camera'],before['player']['position']);assert before['order']['type']=='move'
        page.evaluate("window.centerInputs=[];for(const name of ['pointerdown','touchstart','click','keydown'])document.addEventListener(name,e=>{if(e.isTrusted)window.centerInputs.push([name,e.pointerType||'',e.target?.closest?.('[data-testid]')?.dataset?.testid||'',e.key||'']);},true)")
        if baseline:
            expect(center).to_have_count(0);canvas.focus();page.keyboard.press('Space');after,delta=recentered();no_change(before,after)
            events=page.evaluate('window.centerInputs');assert any(x[0]=='keydown' and x[3]==' ' for x in events),events
            return {'viewport':[w,h],'baseline':True,'heroWasOffscreen':True,'offscreenDistance':dist(before['camera'],before['player']['position']),'touchRecenterAbsent':True,'keyboardSpaceError':delta,'unchangedOrderAndAim':True,'pageErrors':errors}
        expect(center).to_be_visible();expect(center).to_be_enabled()
        controls=[page.get_by_test_id('pause-toggle'),page.get_by_test_id('speed-toggle'),page.get_by_test_id('pointer-lock-toggle'),page.get_by_role('button',name='打开操作说明'),center,page.get_by_test_id('scoreboard-toggle')]
        boxes=[e.bounding_box() for e in controls]
        for e,box in zip(controls,boxes):
            assert box and 0<=box['x'] and 0<=box['y'] and box['x']+box['width']<=w+1 and box['y']+box['height']<=h+1,box
            assert e.evaluate('e=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest("button")===e}')
        for i,a in enumerate(boxes):
            for b in boxes[:i]:assert not(min(a['x']+a['width'],b['x']+b['width'])-max(a['x'],b['x'])>1 and min(a['y']+a['height'],b['y']+b['height'])-max(a['y'],b['y'])>1),(a,b)
        assert boxes[4]['width']>=32 and boxes[4]['height']>=32,boxes[4]
        pause_badge=page.locator('.pause-banner');expect(pause_badge).to_be_visible();badge=pause_badge.bounding_box();assert badge and pause_badge.evaluate('e=>getComputedStyle(e).pointerEvents')=='none'
        for b in boxes+[mm.bounding_box(),*[page.get_by_test_id('ability-'+k).bounding_box() for k in 'QWER']]:
            assert b and not(min(badge['x']+badge['width'],b['x']+b['width'])-max(badge['x'],b['x'])>1 and min(badge['y']+badge['height'],b['y']+b['height'])-max(badge['y'],b['y'])>1),(badge,b)
        center.tap();after,delta=recentered();no_change(before,after);event=page.evaluate('window.centerInputs');assert any(x[:3]==['pointerdown','touch','recenter-hero'] for x in event),event
        # Single tap is a camera jump, not a persistent follow mode: actual
        # native hero movement continues but free camera stays put.
        cam0=after['camera'];advance(.5);moved=snap();assert dist(moved['player']['position'],after['player']['position'])>60 and dist(moved['camera'],cam0)<2,(moved['camera'],cam0);expect(banner).to_contain_text('贯风箭')
        center.tap();again,_=recentered();assert again['order']==moved['order']
        # Actual edge motion remains possible immediately after recenter.
        page.mouse.move(w-2,h*.45);page.wait_for_timeout(280);edge=snap();assert edge['camera']['x']>again['camera']['x']+30,(edge['camera'],again['camera']);assert edge['order']==again['order']
        center.click();mouse,_=recentered();assert mouse['order']==again['order'];expect(banner).to_contain_text('贯风箭')
        # Original Space hold still follows native movement and then releases.
        canvas.focus();page.keyboard.down('Space');advance(.5);follow,_=recentered();assert follow['order']==mouse['order'];page.keyboard.up('Space');free=snap()['camera'];advance(.4);assert dist(snap()['camera'],free)<2
        # Actual paused/resumed touch controls remain visible and usable;
        # the passive status cannot obscure the real button or steal a tap.
        prior=snap()['order'];pause=page.get_by_test_id('pause-toggle');pause.tap();expect(pause).to_contain_text('暂停');pause.tap();expect(pause).to_contain_text('继续');expect(banner).to_contain_text('贯风箭');assert snap()['order']==prior
        assert not errors,errors
        return {'viewport':[w,h],'baseline':False,'heroWasOffscreen':True,'offscreenDistance':dist(before['camera'],before['player']['position']),'touchCenterError':delta,'unchangedOrderAndAim':True,'touchOneShotNotFollow':True,'edgePanAfterCenter':True,'mouseRecenter':True,'keyboardHoldRelease':True,'buttonDimensions':[boxes[4]['width'],boxes[4]['height']],'pauseBadgeNoOverlapAndTap':True,'pageErrors':errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
