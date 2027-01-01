"""Actual sandbox-denied pointer lock and keyboard focus continuity."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,mode,baseline):
    ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,has_touch=True);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        # Real browser-enforced sandbox policy, no JS API mock or synthetic events.
        p.set_content('<html><body style="margin:0;overflow:hidden"><iframe sandbox="allow-scripts allow-same-origin" src="'+url+'" style="width:100vw;height:100vh;border:0;display:block"></iframe></body></html>')
        fr=p.frame_locator('iframe');fr.get_by_test_id('start-game').wait_for();f=p.frames[-1]
        f.evaluate("""()=>{window.r110={errors:[],clicks:[]};document.addEventListener('pointerlockerror',e=>window.r110.errors.push({trusted:e.isTrusted,at:performance.now(),lock:!!document.pointerLockElement}));window.addEventListener('click',e=>{if(e.target?.closest?.('[data-testid=pointer-lock-toggle]'))window.r110.clicks.push({trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null,at:performance.now()})},true)}""")
        if smooth:fr.get_by_test_id('display-quality-menu').tap();expect(fr.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        fr.get_by_test_id('hero-ranger').tap();fr.get_by_test_id('start-game').tap();f.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player')
        c=fr.get_by_test_id('battle-canvas');pause=fr.get_by_test_id('pause-toggle');mm=fr.get_by_test_id('minimap');lock=fr.get_by_test_id('pointer-lock-toggle');banner=fr.get_by_test_id('targeting-status')
        def snap():return f.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def active():return f.evaluate("document.activeElement?.getAttribute('data-testid')")
        def events():return f.evaluate('window.r110')
        def canvas_click():
            xy=[round(w*.5),round(h*.48)];assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.click(*xy);assert active()=='battle-canvas'
        def pause_state(paused):expect(pause).to_contain_text('继续' if paused else '暂停')
        pause.tap();pause_state(True)
        mm.click();mm.click(button='right');p.wait_for_timeout(180);initial=snap()
        assert initial['order']['type']=='move' and initial['timeScale']==.5 and not initial['pointerLocked'] and not f.evaluate('!!document.pointerLockElement')
        assert 1400<initial['camera']['x']<1800 and 900<initial['camera']['y']<1300,initial['camera']
        if mode=='mouse':lock.click()
        elif mode=='touch':lock.tap()
        else:
            canvas_click()
            for _ in range(22):
                if active()=='pointer-lock-toggle':break
                p.keyboard.press('Tab')
            assert active()=='pointer-lock-toggle',active();p.keyboard.press('Enter')
        f.wait_for_function('window.r110.errors.length>0',timeout=5000);expect(lock).to_have_attribute('aria-pressed','false');p.wait_for_timeout(180)
        ev=events();assert ev['errors'] and any(e['trusted'] and not e['lock'] for e in ev['errors']),ev
        click=ev['clicks'][-1];assert click['trusted'] and click['detail']==(0 if mode=='keyboard' else 1),click
        if mode in ('mouse','touch'):assert click['pointerType']==mode,click
        start=snap();assert start['order']==initial['order'] and not start['pointerLocked'] and start['timeScale']==.5
        focus=active()
        if mode=='keyboard' or (baseline and mode=='mouse'):assert focus=='pointer-lock-toggle',focus
        if not baseline and mode!='keyboard':assert focus=='battle-canvas',focus
        available=focus=='battle-canvas'
        # First actual P, then restore paused if it really worked.
        p.keyboard.press('p');p.wait_for_timeout(100);pauseWorks='暂停' in pause.inner_text()
        assert pauseWorks==available,(focus,pause.inner_text())
        if pauseWorks:p.keyboard.press('p');pause_state(True)
        observations={}
        for key,name in [('a','攻击移动'),('q','贯风箭'),('m','强制移动')]:
            before=snap();p.keyboard.press(key);p.wait_for_timeout(130);on=banner.count()>0
            assert on==available,(key,focus,on)
            if on:expect(banner).to_contain_text(name);p.keyboard.press('Escape');expect(banner).to_have_count(0)
            after=snap();assert after['player']['mana']==before['player']['mana'] and after['order']==before['order']
            observations[key]=on
        p.keyboard.press('h');p.wait_for_timeout(150);hold=snap()['order']['type'];assert hold==('hold' if available else 'move'),(hold,focus)
        p.keyboard.press('s');p.wait_for_timeout(150);stop=snap()['order']['type'];assert stop==('idle' if available else 'move'),(stop,focus)
        cam0=snap()['camera'];p.keyboard.down('ArrowRight');p.wait_for_timeout(260);p.keyboard.up('ArrowRight');p.wait_for_timeout(100);cam1=snap()['camera'];dx=cam1['x']-cam0['x'];assert (dx>30 if available else abs(dx)<1e-8),(dx,focus)
        if mode!='keyboard':
            beforeSpace=snap();p.keyboard.press('Space');p.wait_for_timeout(250);afterSpace=snap();player=afterSpace['player']['position']
            jump=math.hypot(afterSpace['camera']['x']-beforeSpace['camera']['x'],afterSpace['camera']['y']-beforeSpace['camera']['y']);assert (jump>500 if available else jump<1e-8),(jump,focus)
        else:
            # Keyboard focus remains accessible after native refusal.
            p.keyboard.press('Tab');assert active()=='recenter-hero',active();jump=None
        # Actual ordinary canvas click restores the original shortcuts (fallback).
        canvas_click();p.keyboard.press('a');expect(banner).to_contain_text('攻击移动');p.keyboard.press('Escape');expect(banner).to_have_count(0)
        p.keyboard.press('q');expect(banner).to_contain_text('贯风箭');p.keyboard.press('Escape');expect(banner).to_have_count(0)
        p.keyboard.press('h');p.wait_for_timeout(120);assert snap()['order']['type']=='hold'
        p.keyboard.press('s');p.wait_for_timeout(120);assert snap()['order']['type']=='idle'
        p.keyboard.press('p');pause_state(False);p.keyboard.press('p');pause_state(True)
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'mode':mode,'baseline':baseline,'click':click,'actualBrowserDenial':ev['errors'],'focusAfterDeniedRequest':focus,'pauseWorked':pauseWorks,'aimWorked':observations,'holdOrder':hold,'stopOrder':stop,'arrowDx':dx,'spaceJump':jump,'actualFallbackCanvasRestored':True,'errors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for mode in ['mouse','touch','keyboard']:scenario(b,a.url,w,h,a.smooth,mode,a.baseline)
        finally:b.close()
