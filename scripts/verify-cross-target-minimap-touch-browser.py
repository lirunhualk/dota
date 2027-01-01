"""Trusted multi-touch across the minimap and battlefield, native order/camera proof."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player')
        assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        p.get_by_test_id('hold-position').tap()
        mm=p.get_by_test_id('minimap');cv=p.get_by_test_id('battle-canvas');banner=p.get_by_test_id('targeting-status')
        if smooth:assert cv.evaluate('e=>e.width===Math.round(e.getBoundingClientRect().width*1.35)')
        else:assert cv.evaluate('e=>e.width===Math.round(e.getBoundingClientRect().width*2)')
        b=mm.bounding_box();assert b
        def pos(fx,fy):
            pt=(b['x']+b['width']*fx,b['y']+b['height']*fy);assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',pt),pt;return pt
        outside=(w*.70,h*.44);assert cv.evaluate('(e,p)=>document.elementFromPoint(...p)===e',outside),outside
        sess=ctx.new_cdp_session(p)
        p.evaluate("""window.r95events=[];for(const name of ['pointerdown','pointermove','pointerup','pointercancel','touchstart','touchend','click'])document.addEventListener(name,e=>{if(e.isTrusted)window.r95events.push({name,id:e.pointerId,primary:e.isPrimary,type:e.pointerType,target:e.target?.dataset?.testid||'',x:e.clientX,y:e.clientY,touches:e.touches?.length});},true)""")
        def touch(kind,points):
            sess.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[{'id':id,'x':pt[0],'y':pt[1],'radiusX':2,'radiusY':2,'force':1} for id,pt in points]});p.wait_for_timeout(130)
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot()')
        def dist(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
        def reset():p.get_by_test_id('hold-position').tap();expect(banner).to_have_count(0);assert snap()['order']['type']=='hold'
        cases=[]
        initial=snap()
        for mode in ('attackMove','moveTarget','camera'):
            for same in (True,False):
                reset()
                if mode!='camera':
                    p.get_by_test_id('attack-move-toggle' if mode=='attackMove' else 'move-target-toggle').tap();expect(banner).to_contain_text('攻击移动 A' if mode=='attackMove' else '强制移动 M')
                a=pos(.43,.48);z=pos(.67,.65);other=pos(.27,.28) if same else outside
                p.evaluate('window.r95events=[]')
                before=snap();touch('touchStart',[(11,a)]);down=snap()
                touch('touchStart',[(11,a),(22,other)]);dual=snap()
                touch('touchMove',[(11,z),(22,other)]);held=snap()
                touch('touchMove',[(22,other)]);release=snap()
                touch('touchEnd',[]);end=snap()
                ev=p.evaluate('window.r95events');prim=[x for x in ev if x['name']=='pointerdown' and x.get('primary') is True];sec=[x for x in ev if x['name']=='pointerdown' and x.get('primary') is False]
                assert len(prim)==len(sec)==1 and prim[0]['target']=='minimap' and sec[0]['target']==('minimap' if same else 'battle-canvas'),ev
                assert any(x['name']=='pointerup' and x.get('id')==prim[0]['id'] for x in ev) and any(x['name']=='pointerup' and x.get('id')==sec[0]['id'] for x in ev),ev
                assert all(s['tick']==initial['tick'] and s['player']['position']==initial['player']['position'] for s in (before,down,dual,held,release,end))
                drift=dist(held['camera'],dual['camera']);changed=end['order']!=before['order'];pending=banner.count()!=0
                if mode!='camera':assert dist(end['camera'],before['camera'])<2,(mode,same,before,end)
                if same or not baseline:
                    assert all(x['order']==before['order'] for x in (down,dual,held,release,end)) and not changed and drift<2 and dist(release['camera'],dual['camera'])<2 and dist(end['camera'],dual['camera'])<2,(mode,same,drift,changed,ev)
                    if mode!='camera':assert pending
                else:
                    if mode=='camera':assert not changed and 800<drift<900,(drift,ev)
                    else:
                        assert changed and release['order'] in (before['order'],end['order']) and not pending,(mode,release['order'],end['order'],ev)
                        assert end['order']['type']==('attackMove' if mode=='attackMove' else 'move') and not end['order'].get('targetId')
                        d=end['order']['destination'];assert abs(d['x']-3200*.67)<40 and abs(d['y']-2200*.65)<40
                cases.append({'mode':mode,'secondOnMap':same,'before':before['order'],'release':release['order'],'after':end['order'],'cameraDrift':drift,'pending':pending,'trusted':ev})
        # Ordinary single-finger behavior must remain, including A/M release-only and normal drag.
        for mode in ('attackMove','moveTarget','camera'):
            reset()
            if mode!='camera':p.get_by_test_id('attack-move-toggle' if mode=='attackMove' else 'move-target-toggle').tap()
            before=snap();touch('touchStart',[(11,pos(.41,.39))]);touch('touchMove',[(11,pos(.61,.62))]);held=snap();touch('touchEnd',[]);end=snap()
            if mode=='camera':
                assert dist(held['camera'],before['camera'])>80 and dist(end['camera'],held['camera'])<2 and end['order']==before['order']
            else:
                assert held['order']==before['order'] and end['order']['type']==('attackMove' if mode=='attackMove' else 'move') and not end['order'].get('targetId')
                d=end['order']['destination'];assert abs(d['x']-3200*.61)<40 and abs(d['y']-2200*.62)<40
                assert dist(end['camera'],before['camera'])<2 and not banner.count()
        assert not errors and snap()['tick']==initial['tick'] and snap()['player']['position']==initial['player']['position'],errors
        return {'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','baseline':baseline,'cases':cases,'ordinarySingleTouch':True,'tick':initial['tick'],'errors':errors}
    finally:ctx.close()
def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');p.add_argument('--smooth',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(browser,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:browser.close()
if __name__=='__main__':main()
